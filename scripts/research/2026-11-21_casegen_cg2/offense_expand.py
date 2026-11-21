# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: N812 — 모듈 한 글자 별칭
"""casegen 죄명 표 확장 제안(구현 회차 CG2 — 제안만, 표 자체는 고치지 않음). 실데이터 읽기만.

학습 몫 형사 판결 후보(CG1 의 자리 고르기와 같은 함수 — 형사·보존 아님·범죄사실 250자 이상·인용만 아님·법령의 적용 있음·구법만 아님)마다
판결 죄명(사건명 낱말)과 해당 법조 열쇠를 모아:
① 지금 표(offense-1)가 덮는 판결 수·죄명 분포
② 표 밖 죄명 낱말 빈도와 「그 낱말 하나만 있는 판결」에서 가장 흔한 해당 조(제안 행의 조)
③ 탐욕 확장 — 표 밖 낱말을 하나씩 더할 때 새로 덮이는 판결 수(판결의 모든 낱말이 표에 있고 그 조가 해당 법조에 있어야 덮임)
④ 제외 범주(성범죄·선거·조세·증권·아동) 유지/해제 두 경우의 덮음
⑤ 제안 행(사본 시트 — offense_table 시트 꼴의 행 + 빈도·새로 덮는 수·범주) — 법정형 구절은 현행 조문 본문에서 「N년 이하의 징역」 꼴 첫 구절 후보

실행: python3 -I scripts/research/2026-11-21_casegen_cg2/offense_expand.py <worktree> <out_dir>
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

WT = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
sys.path.insert(0, str(WT / "tools/casegen/src"))

from pmodel_casegen import _frame as F  # noqa: E402
from pmodel_casegen import judgment as J  # noqa: E402
from pmodel_casegen import offense_table as OT  # noqa: E402
from pmodel_casegen import plan as PL  # noqa: E402
from pmodel_casegen import skeleton as SK  # noqa: E402
from pmodel_casegen.statute import StatuteIndex  # noqa: E402

PREC = Path("/DATA/police-model/output/prep/precedent-clean/202ba460530d")
LAW = Path("/DATA/police-model/output/prep/law-clean/5d7fc3014a2d")
REG = Path("/DATA/police-model/output/pbench/id-registry-v01/a2c512702d56")
MIN_FACTS = 250
EXCLUDED = {
    "sex": (
        "강간",
        "강제추행",
        "추행",
        "성폭력",
        "성매매",
        "성매수",
        "성착취",
        "카메라등이용촬영",
        "촬영물",
        "음란",
        "성적",
        "준강간",
        "유사강간",
        "통신매체이용음란",
    ),
    "election": ("선거", "정치자금"),
    "tax": ("조세", "관세", "지방세", "부가가치세", "세금계산서"),
    "securities": ("자본시장", "증권", "금융투자"),
    "child": ("아동", "청소년", "아청"),
}
#: 경찰 실무 관련 추천 덧붙임(제외 범주 유지 — 탐욕 순서 앞 40 가운데 수사 현장에서 흔한 죄를 사람이 고른 것; 판정 전 제안)
TIER_A = (
    "특정범죄가중처벌등에관한법률위반(절도)",
    "특정범죄가중처벌등에관한법률위반(도주차량)",
    "특정범죄가중처벌등에관한법률위반(뇌물)",
    "컴퓨터등사용사기",
    "강제집행면탈",
    "범인도피",
    "범인도피교사",
    "폭력행위등처벌에관한법률위반(공동주거침입)",
    "폭력행위등처벌에관한법률위반(공동상해)",
    "스토킹범죄의처벌등에관한법률위반",
    "전자금융거래법위반",
    "개인정보보호법위반",
    "집회및시위에관한법률위반",
    "부정수표단속법위반",
    "여신전문금융업법위반",
    "유사수신행위의규제에관한법률위반",
)
_PEN = re.compile(r"(\d+)년\s*이하의\s*징역")


def category(word: str) -> str | None:
    for cat, toks in EXCLUDED.items():
        if any(t in word for t in toks):
            return cat
    return None


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    held = {str(u["doc_id"]) for u in F.iter_shards(REG / "units")}
    statute = StatuteIndex.of(F.iter_shards(LAW / "documents"), want=PL.wanted_laws())
    laws = J.LawNames.of(statute.names_all)
    cands: list[dict] = []
    skip = Counter()
    n = 0
    for row in F.iter_shards(PREC / "documents"):
        n += 1
        src = J.src_of(row)
        if src.get("사건종류명") != "형사":
            skip["not_criminal"] += 1
            continue
        did = str(row["id"])
        if did in held:
            skip["held_out"] += 1
            continue
        view = J.JudgmentView.of(row)
        if view.facts is None:
            skip["facts_missing"] += 1
            continue
        facts = view.body(view.facts)
        if len(facts) < MIN_FACTS:
            skip["facts_short"] += 1
            continue
        if J.by_reference(facts):
            skip["facts_by_reference"] += 1
            continue
        if view.application is None:
            skip["application_missing"] += 1
            continue
        aa = J.applied_articles(view.body(view.application), laws)
        if aa.keys and all(aa.is_old(k) for k in aa.keys):
            skip["old_law_only"] += 1
            continue
        names = [
            x
            for x in SK.split_case_name(str(src.get("사건명") or ""))
            if x not in SK.NOT_OFFENSE_NAMES
        ]
        if not names:
            skip["no_names"] += 1
            continue
        cands.append(
            {
                "id": did,
                "names": [OT.name_key(x) for x in names],
                "keys": list(aa.keys),
                "year": view.decided // 10000 if view.decided else None,
                "court": str(src.get("법원명") or ""),
            }
        )
    table = OT.by_case_name()

    def covered_by(tab: dict[str, str]) -> list[dict]:
        return [c for c in cands if all(w in tab and tab[w] in c["keys"] for w in c["names"])]

    cur = {w: OT.row_key(dict(r)) for w, r in table.items()}
    cur_cov = covered_by(cur)
    freq = Counter(w for c in cands for w in set(c["names"]))
    unknown = {w: f for w, f in freq.items() if w not in cur}
    # 제안 조 = 그 낱말 하나만 있는 판결의 해당 조 가운데 가장 흔한 것(없으면 그 낱말이 든 판결 전체에서)
    single: dict[str, Counter] = defaultdict(Counter)
    anyk: dict[str, Counter] = defaultdict(Counter)
    for c in cands:
        for w in set(c["names"]):
            if w in cur:
                continue
            for k in sorted(set(c["keys"])):
                anyk[w][k] += 1
                if len(set(c["names"])) == 1:
                    single[w][k] += 1
    prop_key = {}
    junk = Counter()
    for w in unknown:
        if w.endswith("피고사건") or w.endswith("사건"):
            junk["case_title_word"] += 1  # 「…등피고사건」 — 사건 제목 꼬리(죄명 아님)
            continue
        law_of_word = re.sub(r"위반.*$", "", w) if "위반" in w else None

        def fits(k: str, law_of_word: str | None = law_of_word) -> bool:
            law, art = k.split("|", 1)
            if law_of_word is not None:
                return law == law_of_word  # 「X법위반(…)」 → X법 조만
            m = re.match(r"제(\d+)조", art)
            return (
                law == "형법" and m is not None and int(m.group(1)) > 86
            )  # 형법 죄명 → 각칙 조만(총칙 제1~86조 — 공범·경합·누범 — 은 죄의 조가 아님)

        ctr = Counter({k: v for k, v in (single[w] or anyk[w]).items() if fits(k)})
        if not ctr:
            ctr = Counter({k: v for k, v in anyk[w].items() if fits(k)})
        if ctr:
            k, m = max(
                ctr.items(), key=lambda x: (x[1], x[0])
            )  # 같은 수면 열쇠 글 순(실행마다 같게 — 해시 순서에 기대지 않음)
            prop_key[w] = (
                k,
                m,
                sum(1 for c in cands if w in c["names"] and len(set(c["names"])) == 1),
            )
        else:
            junk["no_fitting_article"] += 1

    def greedy(allow_excluded: bool, steps: int) -> list[dict]:
        """판결마다 남은 표 밖 낱말 집합 — 표 안 낱말의 조가 해당 법조에 없거나 제안 조가 없으면 죽은 판결(덮일 수 없음)."""
        live: list[set[str]] = []
        for c in cands:
            miss = set()
            dead = False
            for w in set(c["names"]):
                if w in cur:
                    dead = dead or cur[w] not in c["keys"]
                elif (
                    w in prop_key
                    and (allow_excluded or category(w) is None)
                    and prop_key[w][0] in c["keys"]
                ):
                    miss.add(w)
                else:
                    dead = True
            if not dead and miss:
                live.append(miss)
        base = len(cur_cov)
        out = []
        for _ in range(steps):
            gain = Counter(next(iter(m)) for m in live if len(m) == 1)
            if not gain:
                break
            w, g = max(gain.items(), key=lambda x: (x[1], freq[x[0]], x[0]))
            base += g
            live = [m - {w} for m in live]
            live = [m for m in live if m]
            out.append(
                {
                    "word": w,
                    "gain": g,
                    "covered": base,
                    "key": prop_key[w][0],
                    "freq": freq[w],
                    "category": category(w),
                }
            )
        return out

    g_keep = greedy(False, 60)
    g_all = greedy(True, 60)
    # 제안 행(사본 시트) — 제외 범주 유지 판의 탐욕 순서 앞 40
    allart = StatuteIndex.of(F.iter_shards(LAW / "documents"), want=None)
    rows = []
    for i, g in enumerate(g_keep[:40], 1):
        law, art = g["key"].split("|", 1)
        a = allart.article(g["key"])
        body = a.body if a is not None else ""
        m = _PEN.search(body)
        rows.append(
            {
                "rank": i,
                "offense": g["word"],
                "case_names": [g["word"]],
                "law_doc": law,
                "article": art,
                "phrase_candidate": m.group(0) if m else None,
                "max_years_candidate": int(m.group(1)) if m else None,
                "victims": None,
                "property": None,
                "sensitive_slots": None,
                "prosecution": None,
                "freq_in_candidates": g["freq"],
                "new_covered": g["gain"],
                "covered_after": g["covered"],
                "single_name_judgments": prop_key[g["word"]][2],
                "key_share_in_single": prop_key[g["word"]][1],
                "current_article_found": a is not None,
                "evidence": (f"({law} {art}) " + body)[:1500]
                if a is not None
                else "(현행 조문을 찾지 못함)",
                "tier": "A" if g["word"] in TIER_A else "B",
                "status": "제안(판정 전) — victims·property·sensitive_slots·prosecution·phrase 는 두 판정자가 현행 조문과 대조해 채움",
            }
        )
    by_off_cur = Counter(w for c in cur_cov for w in set(c["names"]))
    import hashlib  # noqa: PLC0415

    def sample20(tab: dict[str, str], seed: int = 7, n: int = 20) -> dict:
        cov = covered_by(tab)
        pick = sorted(
            cov, key=lambda c: hashlib.sha256(f"cg-limit:{seed}:{c['id']}".encode()).hexdigest()
        )[:n]
        rows_hit = Counter(tab[w] for c in pick for w in set(c["names"]))
        names_hit = Counter(w for c in pick for w in set(c["names"]))
        fam = Counter(
            "재산"
            if any(x in " ".join(c["names"]) for x in ("사기", "횡령", "배임", "절도", "공갈"))
            else "그 밖"
            for c in pick
        )
        return {
            "covered": len(cov),
            "sample": len(pick),
            "distinct_offense_words": len(names_hit),
            "distinct_articles": len(rows_hit),
            "top_word": names_hit.most_common(1)[0] if names_hit else None,
            "property_share": round(fam["재산"] / len(pick), 3) if pick else None,
            "words": dict(names_hit.most_common()),
        }

    def tab_after(g: list[dict], k: int) -> dict[str, str]:
        t = dict(cur)
        for x in g[:k]:
            t[x["word"]] = x["key"]
        return t

    summary = {
        "inputs": {
            "precedent_clean": PREC.name,
            "law_clean": LAW.name,
            "registry": REG.name,
            "min_facts_chars": MIN_FACTS,
        },
        "judgments_in": n,
        "skipped_before_offense": dict(skip),
        "candidates": len(cands),
        "current": {
            "rows": len(OT.ROWS),
            "covered": len(cur_cov),
            "share": round(len(cur_cov) / len(cands), 4) if cands else None,
            "by_offense": dict(by_off_cur.most_common()),
            "distinct_offense_sets": len({tuple(sorted(set(c["names"]))) for c in cur_cov}),
            "years": dict(
                sorted(Counter(c["year"] for c in cur_cov).items(), key=lambda x: str(x[0]))
            ),
        },
        "unknown_top": dict(Counter(unknown).most_common(60)),
        "unknown_by_category": {
            cat: sum(f for w, f in unknown.items() if category(w) == cat) for cat in EXCLUDED
        },
        "greedy_keep_excluded": g_keep,
        "greedy_all": g_all,
        "multi_name_candidates": sum(1 for c in cands if len(set(c["names"])) > 1),
        "proposal_junk": dict(junk),
        "sample20": {
            "current": sample20(cur),
            "keep+20": sample20(tab_after(g_keep, 20)),
            "keep+40": sample20(tab_after(g_keep, 40)),
            "all+40": sample20(tab_after(g_all, 40)),
            "tierA": sample20({**cur, **{w: prop_key[w][0] for w in TIER_A if w in prop_key}}),
        },
    }
    (OUT / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    with (OUT / "offense_table_proposal.jsonl").open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(
        json.dumps(
            {k: summary[k] for k in ("judgments_in", "candidates", "multi_name_candidates")},
            ensure_ascii=False,
        )
    )
    print("current", summary["current"]["covered"], summary["current"]["share"])
    for lab, g in (("keep", g_keep), ("all", g_all)):
        for cut in (10, 20, 40, 60):
            if len(g) >= cut:
                print(lab, cut, g[cut - 1]["covered"], round(g[cut - 1]["covered"] / len(cands), 4))
        print(lab, "max", len(g), g[-1]["covered"] if g else None)


if __name__ == "__main__":
    main()
