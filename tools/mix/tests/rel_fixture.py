# SPDX-License-Identifier: Apache-2.0
"""판 14(mix.md §46 — 회차 MX-rel) 시험 재료 — blend_fixture.World 에 원천 간 같은 판결 재료 둘을 더함(손으로 짓는 작은 합성 입력).

- 남길 쪽(판례 원천 precedent): 일련번호·사건번호·선고일(정수 8자리 — 실데이터 꼴 ㉠)·법원명·사건 종류가 있는 판결 8.
  하나(번호 5006)는 정제가 뺀 문서(labels.exclude_reason — 거름 excluded_upstream).
- 지울 쪽(115 원천 aihub_115): 번호로 잇고 확인 칸 꼴을 바꾼 판결 10 — 확인 통과(공백 차이·날짜 표기 차이·확인 칸 없음)·사건번호 다름·
  선고일 읽지 못함·선고일 다름·남길 쪽 없음·번호 없음·남길 쪽이 거름으로 빠짐.
- 설정 보기: 저장소 config 의 cpt.relevance_pilot 덩이는 시험이 고른 값으로 갈아 끼움(재료 값 — 사람 값 아님).
  〔회차 MX-rel2 — §46.10 ①〕 판 14 네 파라미터는 명령 blend-relevance 전용(relevance 필수 · epochs_max·epochs_group 받지 않음). cpt.relevance_pilot
  덩이는 혼합 소유 접두 안 — 잎을 blend-relevance 가 읽어 값 대조, cpt.epochs_* 잎은 blend 만 읽음(보기에 그대로 둬도 blend-relevance 는 대조 안 함).
  다른 판 14 파라미터(xdup·aqa·groups)만 고른 시험은 relevance 를 따로 주지 않으면 「중립 등급표」(neutral_relevance — 보기의 cpt.epochs_group·
  epochs_max 를 그대로 옮긴 등급표: 그룹 = 등급, 원천 원소 = 원천 기본, {source, field, equals} 원소 = 규칙)를 함께 줌. 새 명령은 relevance 필수라
  relevance 없이 그 파라미터를 받는 명령이 없음 — 중립 표는 반복을 blend 와 같게 두어 그 파라미터만의 효과를 봄. relevance=None 을 직접 주면
  relevance 없이(blend 거부 시험용).
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import blend_fixture as BF
import census_fixture as CF

#: 남길 쪽 판례 — (번호, 사건번호, 선고일 정수, 법원명, 사건 종류, 정제가 뺐나)
KEEPERS = [
    (5000, "2020도0", 20200101, "대법원", "형사", False),
    (5001, "2020도1", 20200102, "대법원", "형사", False),
    (5002, "2020도2", 20200103, "대법원", "형사", False),
    (5003, "2020도3", 20200104, "대법원", "민사", False),
    (5004, "2020도4", 20200105, "대법원", "민사", False),
    (5005, "2020도5", None, "대법원", "형사", False),
    (5006, "2020도6", 20200107, "대법원", "형사", True),
    (5007, "2020도7", 20200108, "서울고등법원", "형사", False),
]
#: 지울 쪽 115 판결 — (n, 번호, 사건번호, 선고일, 법원명, 사건 종류, 기대 처분)
DELS = [
    (
        0,
        5000,
        "2020도 0",
        "2020-01-01",
        "대법원",
        "형사",
        "both",
    ),  # 공백 차이 · 날짜 표기 차이 → 같은 판결
    (1, "5001", "2020도1", "2020. 1. 2.", "대법원", "민사", "both"),  # 번호가 글 · 「2020. 1. 2.」
    (2, 5002, "2020도999", "2020-01-03", "대법원", "형사", "case_number"),
    (3, 5003, "2020도3", "2020-13-01", "대법원", "민사", "date_unread"),
    (4, 5004, "2020도4", "2020-02-02", "대법원", "형사", "date"),
    (5, 9999, "2021도9", "2021-01-01", "대법원", "형사", "no_keeper"),
    (6, None, "2020도0", "2020-01-01", "대법원", "형사", "no_link"),
    (
        7,
        5005,
        "2020도5",
        "2020-01-06",
        "대법원",
        "형사",
        "serial_only",
    ),  # 남길 쪽 선고일 null → 날짜 확인 생략
    (
        8,
        5006,
        "2020도6",
        "2020년 1월 7일",
        "대법원",
        "형사",
        "both",
    ),  # 남길 쪽이 거름으로 빠짐 → 지울 쪽도 뺌
    (9, 5007, "2020도7", "20200108", "대법원", "형사", "both"),  # 법원명 다름(보고만)
]
DROPPED = {f"aihub_115:{n:04d}" for n, *_r, want in DELS if want in ("both", "serial_only")}
KEPT = {f"aihub_115:{n:04d}" for n, *_r, want in DELS if want not in ("both", "serial_only")}

RELEVANCE: dict[str, Any] = {
    "classes": {
        "criminal": {"tier": "direct", "epochs": 2, "sample_share": None},
        "core_law": {"tier": "direct", "epochs": 2, "sample_share": 1.0},
        "kci": {"tier": "direct", "epochs": 1, "sample_share": None},
        "indirect": {"tier": "indirect", "epochs": 1, "sample_share": None},
        "unrelated": {"tier": "unrelated", "epochs": 1, "sample_share": None},
        "excluded": {"tier": "unrelated", "epochs": 0, "sample_share": None},
    },
    "lists": {"none": {"names": ["없는 법령"], "suffixes": ["", "시행령"]}},
    "rules": [
        {"source": "precedent", "when": {"metadata.src.사건종류명": ["형사"]}, "class": "criminal"},
        {
            "source": "precedent",
            "when": {"metadata.src.사건종류명": ["민사"]},
            "class": "unrelated",
        },
        {"source": "aihub_115", "when": {"metadata.src.사건종류명": ["형사"]}, "class": "criminal"},
        {
            "source": "aihub_115",
            "when": {"metadata.src.사건종류명": ["민사"]},
            "class": "unrelated",
        },
        {
            "source": "law",
            "when": {"metadata.src.법령명_한글": {"list": "none"}},
            "class": "indirect",
        },
    ],
    "source_default": {
        "precedent": "indirect",
        "aihub_115": "indirect",
        "law": "core_law",
        "kci": "kci",
    },
}
XDUP: dict[str, Any] = {"keeper": "precedent", "sources": ["aihub_115"]}
GROUPS: dict[str, Any] = {
    "article_ref": {"forms": ["article_number", "article_title"], "max_share": 0.1}
}


def make_xdup(out: Path, reg: Path) -> tuple[Path, Path]:
    keep = []
    for i, (sn, case, date, court, kind, excl) in enumerate(KEEPERS):
        d = CF.make_doc("precedent", 100 + i, exclude="fixture_dup" if excl else None)
        d["text"] = BF.PAD * 3 + f"남길 판결 {sn}."
        d["metadata"]["src"] = {
            "판례정보일련번호": sn,
            "사건번호": case,
            "선고일자": date,
            "법원명": court,
            "사건종류명": kind,
            "데이터출처명": "대법원",
        }
        keep.append(d)
    dels = []
    for n, sn, case, date, court, kind, _want in DELS:
        d = CF.make_doc("aihub_115", n)
        d["text"] = BF.PAD * 3 + f"지울 판결 {n}."
        src: dict[str, Any] = {
            "사건번호": case,
            "선고일자": date,
            "법원명": court,
            "사건종류명": kind,
        }
        if sn is not None:
            src["판례일련번호"] = sn
        if _want == "serial_only":
            src.pop("사건번호")
        d["metadata"]["src"] = src
        dels.append(d)
    return (
        CF.make_clean(out, "rel-prec-clean", keep, reg, per_shard=50),
        CF.make_clean(out, "rel-115-clean", dels, reg, per_shard=50),
    )


class World(BF.World):
    def __init__(self, root: Path) -> None:
        super().__init__(root)
        self.prec2, self.a115 = make_xdup(self.out, self.reg0)


_AUTO: Any = object()


def neutral_relevance(cpt: dict[str, Any]) -> dict[str, Any]:
    """보기 cfg_cpt 의 epochs_group·epochs_max 를 그대로 옮긴 등급표(반복이 blend 와 같음 — 층은 모두 direct, 재료 값)."""
    eg, em = cpt["epochs_group"], cpt["epochs_max"]
    classes = {g: {"tier": "direct", "epochs": int(em[g]), "sample_share": None} for g in eg}
    rules: list[dict[str, Any]] = []
    dflt: dict[str, str] = {}
    for g, members in eg.items():
        for m in members:
            if isinstance(m, dict):
                rules.append(
                    {"source": m["source"], "when": {m["field"]: [m["equals"]]}, "class": g}
                )
            else:
                dflt[m] = g
    return {"classes": classes, "lists": {}, "rules": rules, "source_default": dflt}


def rel_views(
    *,
    relevance: Any = _AUTO,
    xdup: dict[str, Any] | None = None,
    aqa: float | None = None,
    groups: dict[str, Any] | None = None,
    doc_sample_share: float = 1.0,
    closed_book: bool = False,
    replay_ratio: float = 0.0,
) -> dict[str, Any]:
    # 되새김 0 이 시범 run 과 같은 꼴(cpt.replay_ratio 0 — D2-0603). 0 이면 rel_params 가 되새김 입력을 뺌(replay_not_allowed)
    v = BF.config_views({"cpt.closed_book_qa": closed_book, "cpt.replay_ratio": replay_ratio})
    cpt = v["cfg_cpt"]
    if (
        relevance is _AUTO
    ):  # 머리말 — 다른 판 14 파라미터를 고르면 중립 등급표를 함께(새 명령은 relevance 필수)
        relevance = (
            neutral_relevance(cpt) if any(x is not None for x in (xdup, aqa, groups)) else None
        )
    rp: dict[str, Any] = {"blend_ready": True, "doc_sample_share": doc_sample_share}
    for k, val in (
        ("relevance", relevance),
        ("cross_source_judgments", xdup),
        ("anneal_qa_share", aqa),
        ("qa_form_group_caps", groups),
    ):
        if val is not None:
            rp[k] = copy.deepcopy(val)
    cpt["relevance_pilot"] = rp
    return v


def rel_params(w: World, v: dict[str, Any], **over: Any) -> dict[str, Any]:
    rp = v["cfg_cpt"]["relevance_pilot"]
    p = w.params(v)
    p["corpus"] = [w.ref(w.domain), w.ref(w.prec2), w.ref(w.a115)]
    if p["replay_ratio"] > 0:
        p["corpus"].insert(1, w.ref(w.replay))
    if "relevance" in rp:
        p.pop("epochs_max")
        p.pop("epochs_group")
    for k in ("relevance", "cross_source_judgments", "anneal_qa_share", "qa_form_group_caps"):
        if k in rp:
            p[k] = copy.deepcopy(rp[k])
    p["doc_sample_share"] = rp["doc_sample_share"]
    p.update(over)
    return p
