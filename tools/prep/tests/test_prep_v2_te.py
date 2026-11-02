# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, E501, RUF001, S101, T201, F401 — 시험: 필요한 자리의 늦은 import·긴 줄·전각 글자 시험 입력
"""prep 계약 판 2 수용 시험 PR-14~54(docs/tools/prep.md §17.22) — test-engineer.

계약 문안에서 출발한 시험: 기대값은 계약 글에서 손으로 계산한다. 점검 함수는 prep_v2_te_checks.py, 재료는 prep_v2_te_lib.py.
음성 대조 = 제품 소스 사본에 한 곳을 일부러 깬 변이를 넣어 같은 점검이 실패하는지 본다(`slow` 표시 — 하위 프로세스).
"""

from __future__ import annotations

from pathlib import Path

import prep_v2_te_checks as C
import prep_v2_te_lib as L
import pytest


@pytest.fixture(scope="module")
def env(tmp_path_factory: pytest.TempPathFactory) -> L.Env:
    return L.Env(tmp_path_factory.mktemp("te_env"))


# ───────────────────────── PR-42·PR-54 고정 벡터 ─────────────────────────


def test_pr42_fixed_vectors_match_hand_computed_contract_values(tmp_path: Path) -> None:
    assert L.CHECKS["vectors"](tmp_path) == []


# ───────────────────────── PR-14·15 위생: 정규화·기호 ─────────────────────────


def test_pr14_nfc_and_explicit_char_map(tmp_path: Path) -> None:
    assert L.CHECKS["pr14"](tmp_path) == []


def test_pr15_symbols_keep_remove_and_zones(tmp_path: Path) -> None:
    assert L.CHECKS["pr15"](tmp_path) == []


UNIT_CHECKS = [
    "pr16",
    "pr17",
    "pr18",
    "pr19",
    "pr20",
    "pr21",
    "pr22",
    "pr24",
    "pr25",
    "pr26",
    "pr27",
    "pr28_lines",
    "pr28_overlap",
    "pr34",
    "pr35",
    "pr36",
    "pr42_pr43",
    "pr44",
    "pr44_templates",
    "pr45",
    "pr46",
    "pr47",
    "pr48",
    "pr54",
    "pr42_e2e",
    "regroup",
    "commentary",
    "pr30",
    "pr_collect",
    "pr50_clean",
    "pr27_digits_inputs",
    "pr51",
    "pr53_names",
    "pr53_rules",
    "pr41",
    "cross_dup",
    "cross_eval",
    "cross_eval_null",
    "cross_qa",
    "cross_inputs",
    "cross_surrogate_compare",
    "pr55",
    "pr56",
    "pr57",
    "pr60",
    "pr28_exclude",
]


@pytest.mark.parametrize("name", UNIT_CHECKS)
def test_hygiene_units(name: str, tmp_path: Path) -> None:
    """PR-16 자모 · PR-17 태그 · PR-18 엔터티 · PR-19 제어/안 보이는 글자 · PR-20 PUA · PR-21 공백 · PR-22 「다.」 뒤 공백."""
    assert L.CHECKS[name](tmp_path) == []


@pytest.mark.xfail(
    strict=True,
    reason="구현 결함 후보: cross.phase_qa 의 가림 표지 집합이 mask_tag_map 전체(kind=keep 포함)라 <OECD> 같은 keep 표지가 든 학습 qa 기록에 mask_tag 표시가 붙음 — PR-56 은 표시 없음. cross.py `mask_tags = cp.ts.mask_tag_map` → `mask_marking`",
)
def test_pr56_keep_tag_in_training_qa_has_no_mask_tag_flag(tmp_path: Path) -> None:
    assert L.CHECKS["pr56_cross"](tmp_path) == []


@pytest.mark.slow
def test_pr33_memory_does_not_grow_with_input(tmp_path: Path) -> None:
    """PR-33: 문서 수 10배 fixture 둘의 prep.memory_mb.peak 차이가 고정 몫 안(입력 샤드·출력 샤드가 작을 때)."""
    assert L.CHECKS["pr33"](tmp_path) == []


# ───────────────────────── 음성 대조: 제품 사본에 변이를 넣어 같은 점검이 실패하는지 ─────────────────────────

#: (id, 점검 이름, {파일: [(옛 글, 새 글)]}) — 계약 §17.22 의 「음성 대조」 열의 대역. 옛 글이 사본에 정확히 한 번 없으면 시험이 먼저 실패해 알린다.
MUTANTS: list[tuple[str, str, dict[str, list[tuple[str, str]]]]] = [
    (
        "pr14-nfkc",
        "pr14",
        {
            "hygiene.py": [
                (
                    'unicodedata.normalize("NFC", m.group())',
                    'unicodedata.normalize("NFKC", m.group())',
                ),
                (
                    'unicodedata.is_normalized("NFC", buf.text)',
                    'unicodedata.is_normalized("NFKC", buf.text)',
                ),
            ]
        },
    ),
    (
        "pr15-empty-keep-list",
        "pr15",
        {"hygiene.py": [("cat = cx.ts.keep_category(ch)", "cat = None")]},
    ),
    (
        "pr15-ascii-in-target",
        "pr15",
        {"hygiene.py": [("range(0x80, 0x110000)", "range(0x21, 0x110000)")]},
    ),
    (
        "pr15-no-extra-targets",
        "pr15",
        {
            "hygiene.py": [
                (
                    'extra = "".join(re.escape(c) for c in sorted(self.ts.symbol_extra))',
                    'extra = ""',
                )
            ]
        },
    ),
    (
        "pr16-jamo-for-all-sources",
        "pr16",
        {"clean.py": [("restore_jamo=bool(rule.restore_jamo),", "restore_jamo=True,")]},
    ),
    (
        "pr17-every-angle-word-is-tag",
        "pr17",
        {
            "hygiene.py": [
                (
                    'self._tag_rx = re.compile(rf"</?(?:{els}){_ATTR}\\s*/?>", re.I)',
                    'self._tag_rx = re.compile(rf"</?[A-Za-z][A-Za-z0-9]*{_ATTR}\\s*/?>", re.I)',
                )
            ]
        },
    ),
    (
        "pr17-ignore-form-field-declaration",
        "pr17",
        {
            "hygiene.py": [
                ('if ff and g.startswith("<") and g.endswith(">") and g[1:-1] in ff:', "if False:")
            ]
        },
    ),
    (
        "pr18-single-pass",
        "pr18",
        {"hygiene.py": [("for _ in range(cx.hy.entity_max_passes):", "for _ in range(1):")]},
    ),
    (
        "pr19-nul-deleted",
        "pr19",
        {
            "hygiene.py": [
                (
                    'st["control.nul_to_space"] += 1\n            return " "',
                    'st["control.nul_to_space"] += 1\n            return ""',
                )
            ]
        },
    ),
    (
        "pr20-unmapped-pua-kept",
        "pr20",
        {
            "hygiene.py": [
                (
                    'st[f"pua_top.U+{ord(ch):04X}"] += 1\n        return ""',
                    'st[f"pua_top.U+{ord(ch):04X}"] += 1\n        return ch',
                )
            ]
        },
    ),
    (
        "pr21-list-indent-collapsed",
        "pr21",
        {
            "hygiene.py": [
                ('_INLINE = re.compile(r"(?<=[^\\s])[ ]{2,}")', '_INLINE = re.compile(r"[ ]{2,}")')
            ]
        },
    ),
    (
        "pr22-every-da",
        "pr22",
        {
            "hygiene.py": [
                (
                    '_DA_GAP = re.compile(r"(?<=[가-힣]다)\\.(?=[가-힣])")',
                    '_DA_GAP = re.compile(r"(?<=다)\\.(?=[가-힣])")',
                )
            ]
        },
    ),
    ("pr24-keep-header-lines", "pr24", {"pages.py": [("    if part_lines:\n", "    if False:\n")]}),
    (
        "pr24-append-footnote",
        "pr24",
        {
            "pages.py": [
                (
                    "    info.part_lines = frozenset(part_lines)\n",
                    '    info.part_lines = frozenset(part_lines)\n    buf.apply([(len(buf.text), len(buf.text), "\\n각주 글")])\n',
                )
            ]
        },
    ),
    (
        "pr24-references-never",
        "pr24",
        {"pages.py": [("elif n_ref >= 1 and n_ref * 2 >= len(kinds):", "elif False:")]},
    ),
    (
        "pr24-every-numeric-line-is-page-number",
        "pr24",
        {"pages.py": [("for s, e, ln in (nz[0], nz[-1]) if nz else ():", "for s, e, ln in nz:")]},
    ),
    ("pr24-no-join", "pr24", {"pages.py": [('if text[g:p] != " ":', "if False:")]}),
    (
        "pr25-pipe-as-entity",
        "pr25",
        {"tableconv.py": [(r'c.replace("|", "\\|")', 'c.replace("|", "&#124;")')]},
    ),
    (
        "pr25-no-span-repeat",
        "pr25",
        {
            "tableconv.py": [
                ("for dr in range(c.rowspan):", "for dr in range(1):"),
                ("for dc in range(c.colspan):", "for dc in range(1):"),
            ]
        },
    ),
    (
        "pr25-no-form-table-mark",
        "pr25",
        {
            "tableconv.py": [
                ("if ncells >= min_cells and ncells and empty / ncells > empty_share:", "if False:")
            ]
        },
    ),
    (
        "pr26-keep-irregular-as-code-block",
        "pr26",
        {
            "tableconv.py": [
                (
                    'edits.append((s, e, "\\n" + body + "\\n" if body else "\\n"))',
                    'if rows is not None:\n            edits.append((s, e, "\\n" + body + "\\n" if body else "\\n"))',
                )
            ]
        },
    ),
    (
        "pr27-whole-document-marked",
        "pr27",
        {
            "docclean.py": [
                (
                    '_set_attr(attrs, "table_digit_low", s, e, n)',
                    '_set_attr(attrs, "table_digit_low", 0, n, n)',
                )
            ]
        },
    ),
    (
        "pr27-equal-to-threshold-is-low",
        "pr27",
        {"docclean.py": [("            if r < tmin:\n", "            if r <= tmin:\n")]},
    ),
    (
        "pr28-header-lines-drop-title-too",
        "pr28_lines",
        {"srules.py": [("        return seen[k] > 1\n", "        return True\n")]},
    ),
    (
        "pr28-page-number-lines-always-on",
        "pr28_lines",
        {"srules.py": [("    if r.page_number_lines:\n", "    if True:\n")]},
    ),
    (
        "pr28-overlap-off-by-one",
        "pr28_overlap",
        {
            "docclean.py": [
                (
                    "if any(a <= row.page <= b for a, b in ranges):",
                    "if any(a <= row.page < b for a, b in ranges):",
                )
            ]
        },
    ),
    (
        "pr34-bare-dollar-is-math",
        "pr34",
        {"clean.py": [('math=rule.math == "latex",', "math=True,")]},
    ),
    (
        "pr35-keep-think-markers",
        "pr35",
        {"srules.py": [("    buf.apply(edits)\n    for s, e in spans:", "    for s, e in spans:")]},
    ),
    (
        "pr36-thresholds-hardcoded",
        "pr36",
        {
            "docclean.py": [
                ("marked = hits >= am.keyword_hits_mark or (", "marked = hits >= 5 or ("),
                ("if hits >= am.keyword_hits_strong:", "if hits >= 10:"),
            ]
        },
    ),
    (
        "pr42-no-doc-seed",
        "vectors",
        {
            "surrogate.py": [
                ("source.encode(), doc_id.encode(), key.encode()", "source.encode(), key.encode()")
            ]
        },
    ),
    (
        "pr42-no-doc-seed-names",
        "pr42_pr43",
        {
            "surrogate.py": [
                ("source.encode(), doc_id.encode(), key.encode()", "source.encode(), key.encode()")
            ]
        },
    ),
    (
        "pr43-date-same-value-key",
        "pr42_pr43",
        {
            "surrogate.py": [
                ("cur = cur + _dt.timedelta(days=step)  # type: ignore[operator]", "cur = cur")
            ]
        },
    ),
    (
        "pr43-title-ignored",
        "pr42_pr43",
        {
            "surrogate.py": [
                (
                    '"""호칭 열쇠(§17.3.4 같은 값 규칙): 뒤쪽 호칭이 먼저, 없으면 앞쪽."""\n',
                    '"""호칭 열쇠."""\n    return None\n',
                )
            ]
        },
    ),
    (
        "pr45-court-with-synthetic-name",
        "pr45",
        {"surrogate.py": [('self.court = style == "court"', "self.court = False")]},
    ),
    (
        "pr46-case-insensitive",
        "pr46",
        {
            "surrogate.py": [
                (
                    '_MARK = re.compile(r"<([A-Z][A-Z0-9_]*)>")',
                    '_MARK = re.compile(r"<([A-Za-z][A-Za-z0-9_]*)>")',
                ),
                (
                    "tag = m.group(1)\n            if tag not in self.tags:",
                    "tag = m.group(1).upper()\n            if tag not in self.tags:",
                ),
            ]
        },
    ),
    (
        "pr47-form-field-folded-to-upper",
        "pr47",
        {
            "surrogate.py": [
                (
                    '_MARK = re.compile(r"<([A-Z][A-Z0-9_]*)>")',
                    '_MARK = re.compile(r"<([A-Za-z][A-Za-z0-9_]*)>")',
                ),
                (
                    "tag = m.group(1)\n            if tag not in self.tags:",
                    "tag = m.group(1).upper()\n            if tag not in self.tags:",
                ),
            ]
        },
    ),
    (
        "pr46-unknown-tag-passes-gate",
        "pr46",
        {
            "hygiene.py": [
                ("if tag in cx.ts.mask_tag_map or cx.mask_tags:", "if tag in cx.ts.mask_tag_map:")
            ]
        },
    ),
    (
        "pr46-gate-ignores-math-zone",
        "pr46",
        {
            "hygiene.py": [
                (
                    "        if overlaps(zs_all, zst, *m.span()):\n            continue\n        if tag in cx.ts.mask_tag_map",
                    "        if False:\n            continue\n        if tag in cx.ts.mask_tag_map",
                )
            ]
        },
    ),
    (
        "pr48-no-josa-match",
        "vectors",
        {"surrogate.py": [("if self.ms.synthetic.NAME.josa_match and (", "if False and (")]},
    ),
    (
        "pr48-keep-hanja-paren",
        "vectors",
        {"surrogate.py": [("and self.ms.synthetic.NAME.drop_hanja_paren:", "and False:")]},
    ),
    (
        "pr54-correct-check-digit",
        "pr54",
        {"surrogate.py": [("out.append(str((k + 1 + kb.byte() % 9) % 10))", "out.append(str(k))")]},
    ),
    (
        "pr54-correct-check-digit-vectors",
        "vectors",
        {"surrogate.py": [("out.append(str((k + 1 + kb.byte() % 9) % 10))", "out.append(str(k))")]},
    ),
    (
        "pr54-random-wrong-digit",
        "pr54",
        {
            "surrogate.py": [
                (
                    "out.append(str((k + 1 + kb.byte() % 9) % 10))",
                    'out.append(str((k + 1 + __import__("random").randrange(9)) % 10))',
                )
            ]
        },
    ),
    (
        "pr44-pattern-ignored-n4",
        "pr44",
        {"surrogate.py": [("first = 2 + kb.byte() % 8", "first = kb.byte() % 10")]},
    ),
    (
        "pr42-seed-flows-across-docs",
        "pr42_e2e",
        {
            "surrogate.py": [
                (
                    "source.encode(), doc_id.encode(), key.encode()",
                    "source.encode(), (doc_id + str(_tick())).encode(), key.encode()",
                ),
                (
                    'RULE = "surr-2"\n',
                    'RULE = "surr-2"\n_T = [0]\n\n\ndef _tick():\n    _T[0] += 1\n    return _T[0]\n',
                ),
            ]
        },
    ),
    (
        "pr28-regroup-ignores-author-key",
        "regroup",
        {
            "clean.py": [
                (
                    "if buf and key == buf_key and no == prev_no + 1:",
                    "if buf and no == prev_no + 1:",
                )
            ]
        },
    ),
    (
        "pr32-created-docs-written-at-the-end",
        "regroup",
        {
            "clean.py": [
                ("    docs = counted()\n", "    docs = counted()\n    late: list[Entry] = []\n"),
                (
                    '                yield Entry(rec["id"], rec, "regroup")',
                    '                late.append(Entry(rec["id"], rec, "regroup"))',
                ),
                (
                    "    if rule.commentary_from_qa is not None and qa_dirs:\n        fld =",
                    "    yield from late\n    if rule.commentary_from_qa is not None and qa_dirs:\n        fld =",
                ),
            ]
        },
    ),
    (
        "pr29-reserved-record-commentary-unmarked",
        "commentary",
        {"regmod.py": [('mk.add(commentary_id(u["doc_id"]), "reserved_doc")', "pass")]},
    ),
    (
        "pr52-record-policy-ignored",
        "commentary",
        {
            "regmod.py": [
                (
                    'mk.add(did, "reserved_doc" if pol == "exclude_doc" else "reserved_item")',
                    'mk.add(did, "reserved_item")',
                )
            ]
        },
    ),
    (
        "pr30-only-human-input",
        "pr30",
        {"checks.py": [("if prov not in PROVENANCE_OK:", 'if prov != "human":')]},
    ),
    (
        "pr30-train-deny-accepted",
        "pr30",
        {"checks.py": [('if rt.get("train", "deny") == "deny":', "if False:")]},
    ),
    (
        "pr30-first-failure-only",
        "pr_collect",
        {
            "checks.py": [
                ("    return f, ctx\n\n\ndef _tables", "    return f[:1], ctx\n\n\ndef _tables")
            ]
        },
    ),
    (
        "pr50-purpose-only",
        "pr50_clean",
        {
            "regmod.py": [
                ('    if sum(ev.values()) == 0:\n        return "study"\n', '    return "study"\n')
            ]
        },
    ),
    (
        "pr27-digits-md-unchecked",
        "pr27_digits_inputs",
        {
            "checks.py": [
                ('if ctx.kind == "md" and dm and bi.m.get("content_id") not in dm:', "if False:"),
                ('bi.m.get("content_id") if ctx.kind == "md" else None\n', "None\n"),
            ]
        },
    ),
    (
        "pr51-hyphen-normalized",
        "pr51",
        {
            "docclean.py": [
                (
                    "or v not in run.ccl:",
                    'or v.replace("-", " ") not in {c.replace("-", " ") for c in run.ccl}:',
                )
            ]
        },
    ),
    (
        "pr53-wrong-error-name",
        "pr53_names",
        {
            "checks.py": [
                (
                    '"inputs.one_body",\n                "input_combo_invalid",',
                    '"inputs.one_body",\n                "input_invalid",',
                )
            ]
        },
    ),
    (
        "pr53-ledger-renamed",
        "pr53_rules",
        {"measures.py": [('m["ledger"] = {**led,', 'm["ledger_docs"] = {**led,')]},
    ),
    ("pr41-digest-check-off", "pr41", {"tables.py": [("    if got != sha:\n", "    if False:\n")]}),
    (
        "pr33-whole-input-listed",
        "pr33",
        {"clean.py": [("    docs = counted()\n", "    docs = iter(list(counted()))\n")]},
    ),
    (
        "pr37-no-jaccard-verification",
        "cross_dup",
        {"cross.py": [("            if jac >= nd.threshold:\n", "            if True:\n")]},
    ),
    (
        "pr37-reserved-can-be-rep",
        "cross_dup",
        {
            "cross.py": [
                (
                    "elig = [i for i in full if info[i][2] not in all_doc_units] or sorted(full)",
                    "elig = sorted(full)",
                )
            ]
        },
    ),
    (
        "pr37-of-reserved-never-set",
        "cross_dup",
        {
            "cross.py": [
                ('"of_reserved": bool(of_res and not reserved_self),', '"of_reserved": False,')
            ]
        },
    ),
    (
        "pr38-citation-first-for-stems",
        "cross_eval",
        {
            "cross.py": [
                (
                    '                if kind == "stem":\n                    klass = "item"\n',
                    '                if kind == "stem" and any(d[7] for d in rs if d[5] == "doc"):\n                    st["citation_under_80"] += 1\n                    continue\n                if kind == "stem":\n                    klass = "item"\n',
                )
            ]
        },
    ),
    (
        "pr38-length-only-citation",
        "cross_eval",
        {
            "cross.py": [
                (
                    "                    cited = bool(r[7])\n",
                    "                    cited = r[12] >= 80\n",
                )
            ]
        },
    ),
    (
        "pr38-nfc-and-space-only-normalization",
        "cross_eval",
        {
            "evalmatch.py": [
                ('_KEEP = re.compile(r"[^\\W_]+")', '_KEEP = re.compile(r"\\S+")'),
                (
                    '    return re.sub(r"[\\W_]+", "", nfc(s).lower())',
                    '    return re.sub(r"\\s+", "", nfc(s).lower())',
                ),
                (
                    'kept = re.sub(r"[\\W_]+", "", ch.lower())',
                    'kept = re.sub(r"\\s+", "", ch.lower())',
                ),
            ]
        },
    ),
    (
        "pr38-normalized-coordinates-written",
        "cross_eval",
        {
            "evalmatch.py": [
                (
                    "        return self.orig_starts[i] + off + (1 if end else 0)",
                    "        return npos",
                )
            ]
        },
    ),
    (
        "pr38-floor-minus-one",
        "cross_eval",
        {
            "cross.py": [
                (
                    "EM.build_index([a.dir for a in ctx.eval_qa_ins], eval_ids, int(p.min_chars or 1))",
                    "EM.build_index([a.dir for a in ctx.eval_qa_ins], eval_ids, int(p.min_chars or 1) - 1)",
                )
            ]
        },
    ),
    (
        "pr39-print-hit-text",
        "cross_eval",
        {
            "evalmatch.py": [
                (
                    "                norm, nmap = norm_with_map(text)\n                sid = len(ix.segs)",
                    '                norm, nmap = norm_with_map(text)\n                print("DEBUG eval", text, file=__import__("sys").stderr)\n                sid = len(ix.segs)',
                )
            ]
        },
    ),
    (
        "pr40-labeler-for-all-sources",
        "cross_qa",
        {
            "cross.py": [
                (
                    'rule.labeler_instructions == "mark"\n                    and isinstance(',
                    "True\n                    and isinstance(",
                )
            ]
        },
    ),
    (
        "pr49-different-gate",
        "cross_qa",
        {
            "cross.py": [
                (
                    "hy[cls] += g.items.get(cls, 0)\n",
                    'hy[cls] += g.items.get(cls, 0) if cls != "markup" else 0\n',
                )
            ]
        },
    ),
    (
        "pr49-math-zone-unprotected",
        "cross_qa",
        {"cross.py": [('math=rule.math == "latex",', "math=False,")]},
    ),
    (
        "pr58-missing-qa-source-rule-silently-empty",
        "cross_inputs",
        {
            "checks.py": [
                ("if qsrc is not None and (p.source_rules or {}).get(qsrc) is None:", "if False:")
            ]
        },
    ),
    (
        "pr50-purpose-only-eval-list",
        "cross_inputs",
        {
            "checks.py": [
                ('if regmod.registry_kind(ctx.eval_head) != "eval":', "if ctx.eval_head is None:")
            ]
        },
    ),
    (
        "pr48-compare-on-surrogated-text",
        "cross_surrogate_compare",
        {
            "dedup.py": [
                (
                    "    zs = merge_spans(spans)\n    if not zs:\n        return text\n",
                    "    zs = []\n    if not zs:\n        return text\n",
                )
            ]
        },
    ),
    (
        "pr55-entity-keep-not-excluded-from-gate",
        "pr55",
        {
            "hygiene.py": [
                (
                    "        if ek and m.group()[1:-1] in ek:\n            continue",
                    "        if False:\n            continue",
                )
            ]
        },
    ),
    (
        "pr56-keep-treated-as-delete",
        "pr56",
        {
            "tables.py": [
                (
                    'm = {t: kf for t, kf in self.mask_tag_map.items() if kf[0] != "keep"}',
                    'm = {t: (("UNK", "") if kf[0] == "keep" else kf) for t, kf in self.mask_tag_map.items()}',
                )
            ]
        },
    ),
    (
        "pr56-keep-not-excluded-from-gate",
        "pr56",
        {
            "hygiene.py": [
                (
                    '        if tag in cx.ts.mask_tag_map and cx.ts.mask_tag_map[tag][0] == "keep":\n            continue',
                    "        if False:\n            continue",
                )
            ]
        },
    ),
    (
        "pr57-emit-empty-docs",
        "pr57",
        {
            "docclean.py": [
                (
                    '    if not text.strip():\n        return DocOut({}, {}, st, H.Gate(), {}, {}, dropped="empty_body_after_clean")',
                    '    if False:\n        return DocOut({}, {}, st, H.Gate(), {}, {}, dropped="empty_body_after_clean")',
                )
            ]
        },
    ),
    (
        "pr57-ledger-without-dropped",
        "pr57",
        {
            "measures.py": [
                (
                    'led = {"in": info["in_docs"], "created": created, "out": n_out, "dropped": dropped}',
                    'led = {"in": info["in_docs"], "created": created, "out": n_out, "dropped": {}}',
                )
            ]
        },
    ),
    (
        "pr60-slots-constant-160",
        "pr60",
        {
            "cross.py": [
                (
                    "DD.shingle_crc(DD.shingle_text(cmp)), nd.bands * nd.rows",
                    "DD.shingle_crc(DD.shingle_text(cmp)), 160",
                )
            ]
        },
    ),
    (
        "pr28-exclude-docs-typo-passes",
        "pr28_exclude",
        {
            "checks.py": [
                ("miss = [x.id for x in rule.exclude_docs if x.id not in ids]", "miss = []")
            ]
        },
    ),
    (
        "d0331-sejong-trailing-space",
        "region_single",
        {"tables.py": [("ts.regions.append(sido)\n", 'ts.regions.append(sido + " ")\n')]},
    ),
]


def _mutant_ids() -> list[str]:
    return [m[0] for m in MUTANTS]


@pytest.mark.slow
@pytest.mark.parametrize(("mid", "check_name", "edits"), MUTANTS, ids=_mutant_ids())
def test_negative_control_mutants_are_caught(
    mid: str, check_name: str, edits: dict, tmp_path: Path
) -> None:
    """음성 대조: 변이 사본에서 같은 점검이 문제를 찾아내야 한다(정상 사본에서는 위 양성 시험이 통과)."""
    src = L.mutant(tmp_path, edits, name=mid)
    probs = L.run_check_in(src, check_name, tmp_path)
    print(f"[음성 대조 {mid}] 잡힌 문제 {len(probs)}건 — 첫째: {probs[:1]}")
    assert not any(x.startswith("점검이 끝나지 않음") for x in probs), probs
    assert probs, f"변이 {mid} 가 {check_name} 점검을 통과함 — 시험이 이 결함을 못 잡는다"


# ───────────────────────── PR-23 게이트·고정점 ─────────────────────────

import json  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402

import prep_v2_world as W  # noqa: E402

GATE_CHAR_HIT = 'g.hit("char", f"U+{ord(m.group()):04X}", m.start())'
ZW_REMOVAL = 'buf.sub(_ZERO_WIDTH, lambda _m: (st.update({"control.zero_width": 1}), "")[1])'


def _pr23_world(tmp: Path, edits=None) -> tuple[L.W2, dict]:
    w = L.W2(tmp, edits)
    docs = [
        W.text_doc("s:1", "첫 문서입니다 \u200b 끝 \ufffd ■ 표시. 충분히 긴 본문 문장입니다."),
        W.text_doc("s:2", "깨끗한 둘째 문서의 본문 문장입니다."),
    ]
    t = w.text("synth", docs)
    reg = w.registry([("text", t)], ["synth"])
    return w, w.clean_params({"edition": "processed"}, text=t, registry=reg)


def test_pr23_clean_run_has_zero_gate_and_is_fixed_point(tmp_path: Path, env: L.Env) -> None:
    w, p = _pr23_world(tmp_path)
    r = w.sample_then_full("clean", p, "synth-clean")
    assert r.rc == 0, r.err[-500:]
    m = r.measures()
    assert all(v == 0 for v in m["prep.gate_left_chars"].values()) and all(
        v == 0 for v in m["prep.gate_left_items"].values()
    )
    docs = L.read_docs(r.dir)
    assert "�" not in docs["s:1"]["text"] and "■" not in docs["s:1"]["text"]
    assert (r.dir / "manifest.json").is_file()
    # 고정점: 출력 글을 다시 정제해도 같음
    run = env.build()
    for rec in docs.values():
        assert env.proc(run, rec["text"], rec["id"]).rec["text"] == rec["text"]
    # 단독 postcheck 도 통과
    pc = subprocess.run(
        [sys.executable, "-m", "pmodel_prep", "postcheck", str(r.dir)],
        env={**__import__("os").environ, "PYTHONPATH": str(w.src)},
        capture_output=True,
        text=True,
        cwd=L.REPO,
    )
    assert pc.returncode == 0, pc.stderr[-400:]


def test_pr23_gate_failure_leaves_no_manifest_and_names_the_fix(tmp_path: Path) -> None:
    """음성 대조 ①: 폭 없는 글자(U+200B) 지우기를 끈 대역 → 게이트(글자 칸)가 멈추고 manifest 가 없다. ② 게이트까지 끈 대역은 U+200B 를 남긴 채 통과 — 게이트가 유일한 방어임을 보임."""
    w, p = _pr23_world(tmp_path / "a", {"hygiene.py": [(ZW_REMOVAL, "pass")]})
    r = w.sample_then_full("clean", p, "synth-clean")
    print("[음성 대조 PR-23 ①] rc =", r.rc, "·", (r.st or {}).get("message", "")[:120])
    assert r.rc == 1 and r.st["error_type"] == "postcheck_failed" and "char" in r.st["message"]
    assert (r.run_dir / "gate_left.jsonl").is_file()
    assert "U+200B" in (r.run_dir / "gate_left.jsonl").read_text(encoding="utf-8")
    full_manifests = [
        d
        for d in (w.out / "prep" / "synth-clean").glob("*/manifest.json")
        if not _is_sample(d.parent)
    ]
    assert not full_manifests, "게이트 실패인데 전체 실행 manifest 가 있음"
    w2, p2 = _pr23_world(
        tmp_path / "b", {"hygiene.py": [(ZW_REMOVAL, "pass"), (GATE_CHAR_HIT, "pass")]}
    )
    r2 = w2.sample_then_full("clean", p2, "synth-clean")
    print("[음성 대조 PR-23 ②] 게이트까지 끈 대역 rc =", r2.rc)
    assert r2.rc == 0 and "\u200b" in L.read_docs(r2.dir)["s:1"]["text"]


def _is_sample(d: Path) -> bool:
    rc = (d / "resolved_config.yaml").read_text(encoding="utf-8")
    return '"limit": null' not in rc and "limit: null" not in rc and '"limit":null' not in rc


def test_pr23_postcheck_catches_tampered_artifact_independently(tmp_path: Path) -> None:
    """완성된 산출물의 한 문서에 U+FFFD 를 끼운 사본(manifest 를 뺌) → 독립 재검사가 게이트로 잡는다."""
    import shutil

    from pmodel_prep.shards import read_jsonl_zst, write_jsonl_zst

    w, p = _pr23_world(tmp_path)
    r = w.sample_then_full("clean", p, "synth-clean")
    assert r.rc == 0
    dst = w.out / "prep" / "synth-clean-tamper" / "000000000000"
    shutil.copytree(r.dir, dst)
    (dst / "manifest.json").unlink()
    sh = dst / "documents" / "shard_000000.jsonl.zst"
    recs = list(read_jsonl_zst(sh))
    recs[0]["text"] = recs[0]["text"] + " 끝�"
    write_jsonl_zst(sh, recs)
    pc = subprocess.run(
        [sys.executable, "-m", "pmodel_prep", "postcheck", str(dst)],
        env={**__import__("os").environ, "PYTHONPATH": str(w.src)},
        capture_output=True,
        text=True,
        cwd=L.REPO,
    )
    assert pc.returncode != 0 and "prep.hygiene_gate" in (pc.stdout + pc.stderr), (
        pc.stdout + pc.stderr
    )[-600:]


# ───────────────────────── 구현 결함 후보(xfail) ─────────────────────────


@pytest.mark.xfail(
    strict=True,
    reason="구현 결함 후보: 필수 파라미터(hygiene·tables …)가 빠지면 precheck 가 param_invalid 로 모아 보고하지 않고 `_tables` 의 assert 로 죽음(internal_error·Traceback). checks.py `_tables`/`_precheck_clean` 이 p.tables·p.hygiene None 을 가정",
)
def test_missing_required_params_are_reported_as_param_invalid_not_a_crash(tmp_path: Path) -> None:
    import prep_v2_te_checks as C2

    w = L.W2(tmp_path)
    t = w.text("synth", C2._docs_for())
    reg = w.registry([("text", t)], ["synth"])
    p = w.clean_params({"edition": "processed"}, text=t, registry=reg)
    for k in ("hygiene", "tables", "table_rules"):
        p.pop(k)
    r = w.sample("clean", p, "miss-clean")
    assert r.rc == 2 and (r.st or {}).get("error_type") == "param_invalid", (
        r.rc,
        (r.st or {}).get("error_type"),
    )
    assert "Traceback" not in r.err
    assert {"params.schema"} <= r.items()
