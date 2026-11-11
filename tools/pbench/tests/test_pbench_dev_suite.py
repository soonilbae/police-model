# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 제품 모듈은 늦게 import, 한글 문장(지어낸 문항), 음성 대조 출력 증거
"""pbench `holdout_dev`(기준점용 개발 묶음 — docs/tools/pbench.md §19, 사람 결정 D2-0432 ⑤·조율자 D2-0433 ③) 시험 PB-80~.

입력은 전부 합성 — 기출·2026 기출의 실제 글이 없다(「보기A12」 같은 지어낸 문자열만). 기대값은 이 파일이 **문안(§19.3·§19.4)에서 따로** 셈한다
(`oracle_split` — 제품의 devsuite·checks 함수를 부르지 않는다). 도구는 하위 프로세스(검은 상자)로 돌린다.
음성 대조는 도구 소스 사본에 변이를 심어 돌려 FAIL 하는지 본다(`neg_*`, `-s` 로 잡힌 문구가 보임).

기존 명령(ids·holdout)의 바이트 불변은 PB-91(기준 커밋의 소스와 한 사슬 대조, slow).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
import unicodedata
from pathlib import Path
from types import SimpleNamespace

import pbench_testlib as P
import pytest
import test_pbench_v4_te as V
import zstandard

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / "tools/pbench/src"
BASE_REV = (
    "51740c1"  # holdout_dev 구현 직전(D2-0433 계약 회차 끝) — 기존 명령의 바이트·키 불변 대조 기준
)
SEALED = "polqa_v1_heldout"
NAMES = {
    "suite_main": "suite-tune-v0",
    "suite_pool": "suite-tune-pool-v0",
    "blocklist": "blocklist-tune-v0",
}


# ═════════════════════════ 합성 입력 ═════════════════════════
def squash(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFC", s) if not ch.isspace())


def stem_key(r: dict) -> str:
    """줄기 + 정렬한 보기 열쇠(계약 §16.3 r2 — 이 파일의 독립 구현)."""
    q = r["prompt"]["question"]
    opts = sorted(squash(o["text"]) for o in r["prompt"]["options"])
    return hashlib.sha256((squash(q) + "\x1e" + "\x1f".join(opts)).encode("utf-8")).hexdigest()


def exam_rows(
    source: str,
    plan: dict[str, int],
    subjects: list[str],
    *,
    first: int = 1,
    subset_fmt: str = "경찰공채-{yy}-1/recruit-{yy}-1",
    same_group: tuple[tuple[int, ...], ...] = (),
    same_stem: tuple[tuple[int, ...], ...] = (),
    field: str = "Subject",
) -> list[dict]:
    """연도(YY) → 문항 수. 문항 번호 k 는 first 부터 이어짐. same_group = 같은 ingest group_id 를 갖는 번호들,
    same_stem = 질문·보기가 같고 group_id 는 다른 번호들(연도를 건너 되풀이되는 발문)."""
    rows, k = [], first - 1
    for yy, n in plan.items():
        for _ in range(n):
            k += 1
            r = V.qrec(
                source, f"{k:04d}", options=(f"보기A{k}", f"보기B{k}", f"보기C{k}", f"보기D{k}")
            )
            r["metadata"]["subset"] = subset_fmt.format(yy=yy)
            r["metadata"]["src"] = {field: subjects[k % len(subjects)], "Code": k}
            rows.append(r)
    by = {int(r["id"].rsplit(":", 1)[1]): r for r in rows}
    for grp in same_group:
        for k in grp[1:]:
            by[k]["group_id"] = by[grp[0]]["group_id"]
    for grp in same_stem:
        for k in grp[1:]:
            by[k]["prompt"] = json.loads(json.dumps(by[grp[0]]["prompt"]))
            by[k]["answer"] = json.loads(json.dumps(by[grp[0]]["answer"]))
    return rows


class World:
    """한 출력 루트: 기출 qa(평가 전용 권리) + 2026 봉인 qa + 평가용 보존 목록(ids)."""

    def __init__(
        self,
        tmp: Path,
        rows: list[dict],
        *,
        sealed_rows: list[dict] | None = None,
        source: str = "polqa_v1",
    ):
        self.tmp = Path(tmp)
        self.root = self.tmp / "output"
        self.root.mkdir(parents=True)
        self.source = source
        self.rows = rows
        self.a = V.write_qa(self.root, source, rows, rights=V.EVAL_ONLY)
        self.b = V.write_qa(
            self.root,
            SEALED,
            sealed_rows or exam_rows(SEALED, {"26": 6}, ["헌법"]),
            rights=V.EVAL_ONLY,
        )
        self.n = 0
        self.reg = self.registry([self.a, self.b])

    def registry(self, qa: list[dict], name: str = "id-registry-eval-v0") -> dict:
        rc, _st, log = V.run_ids(
            self.root,
            {"regroup_keys": V.ALL_KEYS, "final_heldout_sources": [SEALED], "qa": qa},
            self.tmp / f"r_ids{len(list(self.tmp.glob('r_ids*')))}",
            name=name,
        )
        assert rc == 0, log[-600:]
        return P.ref(self.root, "pbench", name)

    def params(self, **over) -> dict:
        p = {
            "external": [self.a],
            "registry": self.reg,
            "external_dev": {"task_by": "Subject"},
            "exam_split": {"tune": 30, "gate": 40, "reserve": 6},
            "final_heldout_sources": [SEALED],
            "position": "balanced_cyclic",
        }
        p.update(over)
        return {k: v for k, v in p.items() if v is not None}

    def run(
        self,
        params: dict | None = None,
        *,
        src: Path | None = None,
        outputs: dict | None = None,
        command: str = "holdout_dev",
    ):
        self.n += 1
        rd = self.tmp / f"run{self.n}"
        rd.mkdir()
        (rd / "params.json").write_text(
            json.dumps(
                {
                    "bundle_version": 1,
                    "params": params or self.params(),
                    "outputs": outputs or NAMES,
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        env = dict(os.environ)
        if src is not None:
            env["PYTHONPATH"] = str(src) + os.pathsep + env.get("PYTHONPATH", "")
        p = subprocess.run(
            [
                sys.executable,
                "-m",
                "pmodel_pbench",
                command,
                "--params",
                str(rd / "params.json"),
                "--out",
                str(self.root),
                "--run-dir",
                str(rd),
            ],
            capture_output=True,
            text=True,
            cwd=REPO,
            env=env,
            check=False,
        )
        sp = rd / (
            "status.sample.json" if (params or {}).get("limit") is not None else "status.json"
        )
        st = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else None
        return Run(p.returncode, st, p.stdout + p.stderr, self.root)


class Run:
    def __init__(self, rc: int, st: dict | None, log: str, root: Path):
        self.rc, self.st, self.log, self.root = rc, st, log, root

    def err(self) -> set[str]:
        if not self.st:
            return set()
        rows = {f.get("error") for f in self.st.get("failures") or []}
        return rows or {self.st.get("error_type")}

    def items_failed(self) -> set[str]:
        return {f.get("item") for f in (self.st or {}).get("failures", [])}

    def dir(self, role: str) -> Path:
        assert self.rc == 0, self.log[-800:]
        return self.root / self.st[role]

    def rows(self, role: str) -> list[dict]:
        d = self.dir(role) / "items"
        out: list[dict] = []
        for f in sorted(d.glob("*.jsonl.zst")):
            raw = zstandard.ZstdDecompressor().stream_reader(f.open("rb")).read().decode("utf-8")
            out += [json.loads(x) for x in raw.splitlines() if x.strip()]
        return out

    def measures(self, role: str = "suite_main") -> dict:
        return json.loads((self.dir(role) / "measures.json").read_text(encoding="utf-8"))

    def cid(self, role: str) -> str:
        return json.loads((self.dir(role) / "manifest.json").read_text(encoding="utf-8"))[
            "content_id"
        ]


# ═════════════════════════ 독립 기대값(문안 §19.3·§19.4 에서) ═════════════════════════
def _year(r: dict) -> int:
    m = re.search(r"경찰(?:공채|승진)-(\d{2})", r["metadata"]["subset"])
    return 2000 + int(m.group(1))


def components(rows: list[dict]) -> dict[str, str]:
    """묶음 = 같은 원천 안 group_id ∪ 같은 원천 안 줄기+보기 열쇠의 연결 성분 — 성분 id = group:<성분 안 최소 문항 id>."""
    parent = {r["id"]: r["id"] for r in rows}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    seen: dict[tuple, str] = {}
    for r in rows:
        for key in (("g", r["source"], r["group_id"]), ("q", r["source"], stem_key(r))):
            if key in seen:
                a, b = find(seen[key]), find(r["id"])
                if a != b:
                    parent[max(a, b)] = min(a, b)
            else:
                seen[key] = r["id"]
    members: dict[str, list[str]] = {}
    for r in rows:
        members.setdefault(find(r["id"]), []).append(r["id"])
    return {i: "group:" + min(ms) for ms in members.values() for i in ms}


def oracle_split(rows: list[dict], gate: int, tune: int, seed: int = 0) -> dict[str, set[str]]:
    comp = components(rows)
    by_comp: dict[str, list[dict]] = {}
    for r in rows:
        by_comp.setdefault(comp[r["id"]], []).append(r)
    cyear = {c: min(_year(r) for r in rs) for c, rs in by_comp.items()}
    n_year: dict[int, int] = {}
    for c, rs in by_comp.items():
        n_year[cyear[c]] = n_year.get(cyear[c], 0) + len(rs)
    total = sum(n_year.values())
    want = min(gate, total)
    quota = {y: want * n // total for y, n in n_year.items()}
    left = want - sum(quota.values())
    for y in sorted(n_year, key=lambda y: (-(want * n_year[y] % total), y))[:left]:
        quota[y] += 1

    def rank(cs):
        return sorted(
            cs, key=lambda c: (hashlib.sha256(f"exam-split:{seed}:{c}".encode()).hexdigest(), c)
        )

    gate_c: set[str] = set()
    for y in sorted(n_year):
        got = 0
        for c in rank([c for c in by_comp if cyear[c] == y]):
            if got >= quota[y]:
                break
            gate_c.add(c)
            got += len(by_comp[c])
    tune_c: set[str] = set()
    got = 0
    for c in rank([c for c in by_comp if c not in gate_c]):
        if got >= tune:
            break
        tune_c.add(c)
        got += len(by_comp[c])
    out: dict[str, set[str]] = {"gate": set(), "main": set(), "pool": set()}
    for c, rs in by_comp.items():
        out["gate" if c in gate_c else "main" if c in tune_c else "pool"] |= {r["id"] for r in rs}
    out["quota"] = quota  # type: ignore[assignment]
    return out


def oracle_pool(rows: list[dict], task_of, n: int, seed: int = 0) -> set[str]:
    comp = components(rows)
    by_task: dict[str, set[str]] = {}
    for r in rows:
        by_task.setdefault(task_of(r), set()).add(comp[r["id"]])
    chosen: set[str] = set()
    for t, cs in by_task.items():
        rk = sorted(
            cs, key=lambda c: (hashlib.sha256(f"pool:{seed}:{t}:{c}".encode()).hexdigest(), c)
        )
        chosen |= set(rk[: min(n, len(cs) // 2)])
    return {r["id"] for r in rows if comp[r["id"]] in chosen}


def sha_ids(ids) -> str:
    return hashlib.sha256("\n".join(sorted(ids)).encode("utf-8")).hexdigest()


PLAN = {"22": 40, "23": 30, "24": 20, "25": 10}
SUBJECTS = ["헌법", "형사법", "경찰학"]


@pytest.fixture(scope="module")
def basic(tmp_path_factory):
    """묶음이 섞인 기출 100 문항(같은 group_id 셋 · 연도를 건너 되풀이되는 발문 쌍) + 실행 결과."""
    rows = exam_rows(
        "polqa_v1",
        PLAN,
        SUBJECTS,
        same_group=((3, 4, 5), (50, 51)),
        same_stem=((10, 60), (22, 85), (41, 95)),
    )
    w = World(tmp_path_factory.mktemp("dev_basic"), rows)
    return w, w.run()


# ═════════════════════════ PB-80 단위 ═════════════════════════
def test_pb80_apportion_largest_remainder():
    from pmodel_pbench import devsuite as D

    q = D.apportion({2022: 40, 2023: 30, 2024: 20, 2025: 10}, 33)
    assert sum(q.values()) == 33 and q == {2022: 13, 2023: 10, 2024: 7, 2025: 3}
    # 잔여 같음 → 작은 연도 먼저: 3 을 둘에 → 1.5 씩
    assert D.apportion({2023: 5, 2022: 5}, 3) == {2022: 2, 2023: 1}
    assert D.apportion({}, 5) == {}
    assert all(
        v <= c for c, v in zip((7, 1, 1), D.apportion({1: 7, 2: 1, 3: 1}, 6).values(), strict=True)
    )


@pytest.mark.parametrize(
    ("subset", "year"),
    [
        ("경찰공채-22-1/recruit-22-1", 2022),
        ("경찰승진-23/promotion-23", 2023),
        ("경찰시험/경찰공채-25-2/x", 2025),
        ("경찰공채-22-1", 2022),
        ("police-22-1/recruit", None),  # 회차 이름이 아님
        ("경찰공채-2022-1/x", None),  # 두 자리가 아님
        (None, None),
    ],
)
def test_pb80_exam_year_reads_only_the_round_name(subset, year):
    from pmodel_pbench import devsuite as D

    assert D.exam_year({"metadata": {"subset": subset}}) == year


def test_pb80_field_value_blank_is_none_and_int_is_text():
    from pmodel_pbench import devsuite as D

    f = lambda v: D.field_value({"metadata": {"src": {"c": v}}}, "c")  # noqa: E731
    assert (
        f("헌법") == "헌법"
        and f(7) == "7"
        and f("  ") is None
        and f(None) is None
        and f(True) is None
    )
    assert D.field_value({"metadata": {}}, "c") is None


def test_pb80_assignment_ignores_input_order():
    """같은 입력은 순서가 달라도 같은 배정(해시 순서는 성분 id 로 — 입력 순서·일꾼 수와 무관)."""
    from pmodel_pbench import devsuite as D

    rows = exam_rows("polqa_v1", PLAN, SUBJECTS, same_group=((3, 4, 5),), same_stem=((10, 60),))
    p = SimpleNamespace(
        external_dev=SimpleNamespace(task_by="Subject"),
        exam_split=SimpleNamespace(gate=40, tune=30),
    )
    items, _d, _n = D.load_items([("external[0]", rows)], p)
    out = []
    for order in (items, items[::-1], sorted(items, key=lambda x: hash(x["id"]) % 7)):
        comp = D.components(order)
        out.append((comp, D.assign_exam(order, comp, 40, 30, 0)["gate_ids"]))
    assert out[0] == out[1] == out[2]


def test_pb80_load_items_counts_context_records():
    """지문이 필요한 문항(context_mode ≠ none)은 지문을 접어 싣고(§19.10) 셈해 보고한다 — 지문을 얻지 못하면 조용히 싣지 않고 거부(PB-92 가 종단으로 증명)."""
    from pmodel_pbench import _frame as F
    from pmodel_pbench import devsuite as D

    rows = exam_rows("polqa_v1", {"22": 3}, SUBJECTS)
    rows[1]["prompt"]["context_mode"] = "ref"
    rows[1]["doc_ref"] = {"doc_id": "doc:x", "resolved": True, "src_key": "k", "src_value": "x"}
    p = SimpleNamespace(external_dev=SimpleNamespace(task_by="Subject"), exam_split=None)
    items, _d, _n = D.load_items([("external[0]", rows)], p, {"doc:x": "가상지문"})
    assert [it["_ctx"] for it in items] == [False, True, False]
    assert items[1]["prompt"]["question"] == "가상지문\n\n" + rows[1]["prompt"]["question"]
    with pytest.raises(F.Fail) as e:  # context 입력이 없으면 input_invalid
        D.load_items([("external[0]", rows)], p)
    assert e.value.error == "input_invalid"


# ═════════════════════════ PB-81 시험 묶음·풀·봉인 후보 ═════════════════════════
def test_pb81_exam_split_matches_independent_oracle(basic):
    w, r = basic
    assert r.rc == 0, r.log[-800:]
    want = oracle_split(w.rows, 40, 30)
    main, pool = r.rows("suite_main"), r.rows("suite_pool")
    assert {x["id"] for x in main} == want["main"]
    assert {x["id"] for x in pool} == want["pool"]
    ex = r.measures()["pbench.dev"]["exam_split"]
    assert set(ex["gate_ids"]) == want["gate"] and ex["gate_ids"] == sorted(want["gate"])
    assert ex["gate_ids_sha256"] == sha_ids(want["gate"])
    assert ex["gate_total"] == len(want["gate"]) and ex["gate_requested"] == 40
    assert {y: v["quota"] for y, v in ex["gate_by_year"].items()} == {
        str(y): q for y, q in want["quota"].items()
    }  # type: ignore[attr-defined]
    assert sum(v["quota"] for v in ex["gate_by_year"].values()) == 40


def test_pb81_gate_items_are_in_no_output_and_ledger_counts_them(basic):
    w, r = basic
    gate = set(r.measures()["pbench.dev"]["exam_split"]["gate_ids"])
    assert gate
    for role in ("suite_main", "suite_pool"):
        assert not gate & {x["id"] for x in r.rows(role)}
    # 문항 글(질문·보기)도, 그 글에서 지은 차단 열쇠도 어느 산출에도 없다 — 봉인 후보 id 는 measure 에만 있고 보존 ID 목록(id 층)에는 원래 있다
    from pmodel_pbench import norm as N

    by_id = {x["id"]: x for x in w.rows}
    texts = {by_id[i]["prompt"]["question"] for i in gate}
    keys = {N.key_question(t) for t in texts}
    out_text = json.dumps(
        [r.rows(role) for role in ("suite_main", "suite_pool")], ensure_ascii=False
    )
    assert not any(t in out_text for t in texts)
    bl = r.dir("blocklist")
    der = []
    for f in sorted((bl / "derived").glob("*.jsonl.zst")):
        raw = zstandard.ZstdDecompressor().stream_reader(f.open("rb")).read().decode("utf-8")
        der += [json.loads(x)["key"] for x in raw.splitlines() if x.strip()]
    assert der and not keys & set(der)
    led = r.measures()["pbench.ledger"]
    assert (
        led["in"] == 100
        and led["out"] == 100 - len(gate)
        and led["dropped"]["gate_withheld"] == len(gate)
    )
    assert r.measures()["pbench.dev"]["gate_withheld"] == len(gate)


def test_pb81_pool_and_exam_are_disjoint_by_id_and_group_and_stem(basic):
    w, r = basic
    main, pool = r.rows("suite_main"), r.rows("suite_pool")
    assert main and pool
    assert not {x["id"] for x in main} & {x["id"] for x in pool}
    assert not {x["group_id"] for x in main} & {x["group_id"] for x in pool}
    by_id = {x["id"]: x for x in w.rows}
    assert not {stem_key(by_id[x["id"]]) for x in main} & {stem_key(by_id[x["id"]]) for x in pool}


def test_pb81_components_never_straddle_gate_exam_pool(basic):
    """같은 group_id 와 연도를 건너 되풀이되는 발문(줄기+보기가 같은 문항)은 gate·tune·풀 가운데 한 쪽에만 있다."""
    w, r = basic
    side = {}
    for role, nm in (("suite_main", "main"), ("suite_pool", "pool")):
        side.update(dict.fromkeys((x["id"] for x in r.rows(role)), nm))
    side.update(dict.fromkeys(r.measures()["pbench.dev"]["exam_split"]["gate_ids"], "gate"))
    assert len(side) == 100
    comp = components(w.rows)
    for cid in set(comp.values()):
        assert len({side[i] for i in comp if comp[i] == cid}) == 1, cid
    assert len(set(comp.values())) < 100 - 4, "시험 자료에 묶음이 합쳐진 문항이 있어야 함"


def test_pb81_task_is_source_field_and_tier_main(basic):
    w, r = basic
    for role in ("suite_main", "suite_pool"):
        assert json.loads((r.dir(role) / "access.json").read_text(encoding="utf-8")) == {
            "tier": "main"
        }
        for x in r.rows(role):
            subj = next(y for y in w.rows if y["id"] == x["id"])["metadata"]["src"]["Subject"]
            assert x["task"] == f"external:polqa_v1:{subj}"
            assert x["exposure"] == {"question": "unknown", "source_text": "external"}
    tasks = r.measures()["pbench.dev"]["tasks"]
    assert set(tasks) == {f"external:polqa_v1:{s}" for s in SUBJECTS}
    assert sum(v["suite"] for v in tasks.values()) == len(r.rows("suite_main"))
    assert sum(v["pool"] for v in tasks.values()) == len(r.rows("suite_pool"))
    hdr = json.loads((r.dir("suite_pool") / "suite.json").read_text(encoding="utf-8"))
    assert (
        hdr["purpose"] == "dev"
        and hdr["dev"]["role"] == "pool"
        and hdr["dev"]["gate_ids_sha256"]
        == r.measures()["pbench.dev"]["exam_split"]["gate_ids_sha256"]
    )


def test_pb81_tune_reaches_target_and_pool_is_the_rest(basic):
    w, r = basic
    ex = r.measures()["pbench.dev"]["exam_split"]
    assert (
        ex["tune_requested"] == 30 and ex["tune"] >= 30 and ex["tune"] == len(r.rows("suite_main"))
    )
    assert (
        ex["pool"] == len(r.rows("suite_pool"))
        and ex["gate_total"] + ex["tune"] + ex["pool"] == 100
    )
    assert ex["dev_dropped_by_merge"] is None, "v0.1 이 나오기 전에는 모름 — 0 이 아니라 null"


def test_pb81_non_dev_measures_are_null_for_other_commands_and_pool_per_task_absent(basic):
    _w, r = basic
    dev = r.measures()["pbench.dev"]
    assert (
        dev["pool_per_task"] is None and dev["context_items"] == 0 and dev["task_by"] == "Subject"
    )


# ═════════════════════════ PB-82 몫 초과·결정성 ═════════════════════════
def test_pb82_overshoot_is_measured_when_the_last_group_exceeds_the_quota(tmp_path):
    rows = exam_rows(
        "polqa_v1",
        {"22": 30, "23": 30},
        SUBJECTS,
        same_group=tuple(tuple(range(s, s + 3)) for s in range(1, 61, 3)),
    )
    w = World(tmp_path, rows)
    r = w.run(w.params(exam_split={"tune": 6, "gate": 10, "reserve": 6}))
    assert r.rc == 0, r.log[-800:]
    ex = r.measures()["pbench.dev"]["exam_split"]
    want = oracle_split(rows, 10, 6)
    assert set(ex["gate_ids"]) == want["gate"]
    assert ex["gate_total"] >= 10 and ex["gate_total"] % 3 == 0  # 묶음(3 문항)째 담음
    assert ex["gate_overshoot"] == ex["gate_total"] - 10 > 0
    assert all(
        v["gate"] >= v["quota"] and v["overshoot"] == v["gate"] - v["quota"]
        for v in ex["gate_by_year"].values()
    )


def test_pb82_same_input_same_split_across_roots_and_seed_changes_it(tmp_path):
    rows = exam_rows("polqa_v1", PLAN, SUBJECTS)
    a, b = World(tmp_path / "a", rows), World(tmp_path / "b", rows)
    ra, rb = a.run(), b.run()
    assert ra.rc == rb.rc == 0
    for role in NAMES:
        assert ra.cid(role) == rb.cid(role), role
    assert (
        ra.measures()["pbench.dev"]["exam_split"]["gate_ids"]
        == rb.measures()["pbench.dev"]["exam_split"]["gate_ids"]
    )
    rs = a.run(a.params(seed=7))
    assert (
        rs.rc == 0
        and set(rs.measures()["pbench.dev"]["exam_split"]["gate_ids"])
        == oracle_split(rows, 40, 30, 7)["gate"]
    )
    assert (
        set(rs.measures()["pbench.dev"]["exam_split"]["gate_ids"])
        != oracle_split(rows, 40, 30, 0)["gate"]
    )


def test_pb82_rerun_is_a_cache_hit_with_the_same_ids(tmp_path):
    w = World(tmp_path, exam_rows("polqa_v1", PLAN, SUBJECTS))
    r1, r2 = w.run(), w.run()
    assert r1.rc == r2.rc == 0 and r2.st["cached"] == dict.fromkeys(NAMES, True)
    assert r1.st["suite_main"] == r2.st["suite_main"]


# ═════════════════════════ PB-83 풀 방식(일반 능력) ═════════════════════════
def test_pb83_pool_per_task_takes_groups_by_hash_and_caps_at_half(tmp_path):
    rows = []
    k = 0
    for cat, n in (("법학", 14), ("경찰", 9), ("작은분야", 3)):
        for _ in range(n):
            k += 1
            r = V.qrec(
                "bench_kmmlu_redux",
                f"{k:04d}",
                options=(f"보기A{k}", f"보기B{k}", f"보기C{k}", f"보기D{k}"),
            )
            r["metadata"]["src"] = {"category": cat}
            r["metadata"]["subset"] = "kmmlu_redux/test"
            rows.append(r)
    w = World(tmp_path, rows, source="bench_kmmlu_redux")
    p = w.params(external_dev={"task_by": "category", "pool_per_task": 4}, exam_split=None)
    r = w.run(p)
    assert r.rc == 0, r.log[-800:]
    want = oracle_pool(
        rows, lambda x: f"external:bench_kmmlu_redux:{x['metadata']['src']['category']}", 4
    )
    main, pool = r.rows("suite_main"), r.rows("suite_pool")
    assert {x["id"] for x in pool} == want and {x["id"] for x in main} == {
        x["id"] for x in rows
    } - want
    dev = r.measures()["pbench.dev"]
    assert dev["exam_split"] is None and dev["gate_withheld"] == 0
    got = dev["pool_per_task"]["by_task"]
    assert {t: (v["groups"], v["pool_groups"]) for t, v in got.items()} == {
        "external:bench_kmmlu_redux:법학": (14, 4),
        "external:bench_kmmlu_redux:경찰": (9, 4),
        "external:bench_kmmlu_redux:작은분야": (3, 1),
    }
    assert {t: v["pool"] for t, v in dev["tasks"].items()} == {
        "external:bench_kmmlu_redux:법학": 4,
        "external:bench_kmmlu_redux:경찰": 4,
        "external:bench_kmmlu_redux:작은분야": 1,
    }
    assert not {x["id"] for x in main} & {x["id"] for x in pool}


def test_pb83_pool_never_splits_a_repeated_question_and_pool_none_means_empty_pool(tmp_path):
    rows = []
    for k in range(1, 25):
        r = V.qrec(
            "bench_kmmlu_redux",
            f"{k:04d}",
            options=(f"보기A{k}", f"보기B{k}", f"보기C{k}", f"보기D{k}"),
        )
        r["metadata"]["src"] = {"category": "법학" if k % 2 else "경찰"}
        r["metadata"]["subset"] = "kmmlu_redux/test"
        rows.append(r)
    by = {int(r["id"][-4:]): r for r in rows}
    for a, b in ((1, 2), (3, 6), (5, 8), (7, 10)):  # 같은 발문이 두 분야에 걸침
        by[b]["prompt"], by[b]["answer"] = by[a]["prompt"], by[a]["answer"]
    w = World(tmp_path, rows, source="bench_kmmlu_redux")
    r = w.run(w.params(external_dev={"task_by": "category", "pool_per_task": 5}, exam_split=None))
    assert r.rc == 0, r.log[-800:]
    pool = {x["id"] for x in r.rows("suite_pool")}
    assert pool == oracle_pool(
        rows, lambda x: f"external:bench_kmmlu_redux:{x['metadata']['src']['category']}", 5
    )
    comp = components(rows)
    for c in set(comp.values()):
        assert len({i in pool for i in comp if comp[i] == c}) == 1, (
            "같은 발문이 풀과 시험으로 갈라짐"
        )
    r0 = w.run(w.params(external_dev={"task_by": "category"}, exam_split=None))
    assert r0.rc == 0 and r0.rows("suite_pool") == [] and len(r0.rows("suite_main")) == 24
    assert r0.measures()["pbench.dev"]["pool_per_task"] is None


# ═════════════════════════ PB-84 시작 전 거부 ═════════════════════════
def test_pb84_final_source_in_input_is_refused(tmp_path):
    w = World(tmp_path, exam_rows("polqa_v1", PLAN, SUBJECTS))
    r = w.run(w.params(external=[w.a, w.b]))
    assert (
        r.rc == 2
        and r.err() == {"input_invalid"}
        and "inputs.dev_no_final_sources" in r.items_failed()
    ), r.log[-500:]
    assert SEALED in r.log
    # 목록을 비워도 보존 ID 목록의 사유(final_reserve)가 같은 거부를 낸다 — 레시피가 목록을 안 실어도 봉인 원천이 새지 않게
    r2 = w.run(w.params(external=[w.b], final_heldout_sources=[]))
    assert r2.rc == 2 and "inputs.dev_no_final_sources" in r2.items_failed()


def test_pb84_missing_or_blank_task_field_is_refused_not_grouped_as_other(tmp_path):
    rows = exam_rows("polqa_v1", PLAN, SUBJECTS)
    rows[7]["metadata"]["src"]["Subject"] = "  "
    rows[8]["metadata"]["src"].pop("Subject")
    w = World(tmp_path, rows)
    r = w.run()
    assert r.rc == 2 and r.err() == {"input_invalid"} and "params.dev_fields" in r.items_failed(), (
        r.log[-500:]
    )
    assert "Subject" in r.log and "기타" in r.log
    assert w.run(w.params(external_dev={"task_by": "없는필드"})).rc == 2


def test_pb84_unreadable_round_name_is_refused_only_when_exam_split_is_asked(tmp_path):
    rows = exam_rows("polqa_v1", PLAN, SUBJECTS)
    rows[0]["metadata"]["subset"] = "회차미상/x"
    w = World(tmp_path, rows)
    r = w.run()
    assert r.rc == 2 and "params.dev_fields" in r.items_failed() and "시행 연도" in r.log
    assert (
        w.run(w.params(exam_split=None, external_dev={"task_by": "Subject", "pool_per_task": 2})).rc
        == 0
    )


def test_pb84_input_record_missing_from_the_registry_is_refused(tmp_path):
    rows = exam_rows("polqa_v1", PLAN, SUBJECTS)
    w = World(tmp_path, rows)
    # 기록 하나가 모자란 입력으로 만든 목록 — 목록에 고정되지 않은 문항은 개발 묶음이 되지 않는다
    short = V.write_qa(w.root, "polqa_v1", rows[:-1], rights=V.EVAL_ONLY, name="polqa-v1-short")
    reg = w.registry([short, w.b], name="id-registry-eval-short")
    r = w.run(w.params(registry=reg))
    assert (
        r.rc == 2
        and r.err() == {"input_invalid"}
        and "inputs.external_registered" in r.items_failed()
    ), r.log[-500:]


def test_pb84_exam_split_larger_than_the_input_is_refused_in_a_full_run_but_not_a_sample(tmp_path):
    w = World(tmp_path, exam_rows("polqa_v1", {"22": 12, "23": 8}, SUBJECTS))
    r = w.run(w.params(exam_split={"tune": 30, "gate": 40, "reserve": 6}))
    assert r.rc == 2 and "params.exam_split_feasible" in r.items_failed(), r.log[-500:]
    s = w.run({**w.params(exam_split={"tune": 30, "gate": 40, "reserve": 6}), "limit": 2})
    assert s.rc == 0, s.log[-800:]
    ex = s.measures()["pbench.dev"]["exam_split"]
    assert ex["gate_total"] < ex["gate_requested"] and s.measures()["pbench.sample"]["limit"] == 2
    led = s.measures()["pbench.ledger"]
    assert led["in"] == led["out"] + sum(led["dropped"].values())


def test_pb84_rights_evaluate_deny_is_refused(tmp_path):
    rows = exam_rows("polqa_v1", PLAN, SUBJECTS)
    w = World(tmp_path, rows)
    deny = V.write_qa(
        w.root, "polqa_v1", rows, rights={**V.EVAL_ONLY, "evaluate": "deny"}, name="polqa-v1-deny"
    )
    r = w.run(w.params(external=[deny]))
    assert r.rc == 2 and "rights_action_denied" in r.err(), r.log[-500:]


@pytest.mark.parametrize(
    ("over", "needle"),
    [
        (
            {
                "exam_split": {"tune": 3, "gate": 4},
                "external_dev": {"task_by": "Subject", "pool_per_task": 3},
            },
            "함께 줄 수 없",
        ),
        ({"external_dev": {"task_by": "Subject", "pool_per_task": -1}}, "pool_per_task"),
        ({"external_dev": {"task_by": ""}}, "task_by"),
        ({"exam_split": {"tune": 3, "gate": 4, "extra": 1}}, "exam_split"),
        ({"external_dev": None}, "external_dev"),
        ({"external": []}, "external"),
        ({"tiers": ["main"]}, "tiers"),
        ({"candidates": []}, "candidates"),
    ],
)
def test_pb85_param_schema_is_strict(basic, over, needle):
    w, _r = basic
    r = w.run(w.params(**over))
    assert r.rc == 2 and r.err() == {"param_invalid"}, r.log[-400:]
    assert needle in r.log


def test_pb85_dev_keys_are_refused_by_holdout_and_ids_and_the_message_names_the_owner(basic):
    w, _r = basic
    for cmd in ("holdout", "ids"):
        r = w.run(
            {"external_dev": {"task_by": "Subject"}, "exam_split": {"tune": 1, "gate": 1}},
            command=cmd,
            outputs={},
        )
        assert r.rc == 2 and r.err() == {"param_invalid"} and "holdout_dev" in r.log, (
            cmd,
            r.log[-400:],
        )
    r = w.run(
        {"registry": w.reg, "external": [w.a], "candidates": [w.a], "position": "balanced_cyclic"},
        command="holdout_dev",
    )
    assert r.rc == 2 and "candidates" in r.log and "holdout 명령의 것" in r.log


# ═════════════════════════ PB-86 사후 검사·단독 재검사 ═════════════════════════
def test_pb86_standalone_postcheck_passes_on_every_dev_artifact(basic):
    from pmodel_pbench import checks as C

    w, r = basic
    for role in NAMES:
        found = C.postcheck(r.dir(role), out=w.root)
        assert not found, [(x.item, x.message) for x in found]


def _tamper_measure(d: Path, fn) -> None:
    mp = d / "measures.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    fn(m)
    mp.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")


def test_pb86_postcheck_catches_a_forged_gate_list_and_hash(basic, tmp_path):
    from pmodel_pbench import checks as C

    w, r = basic
    d = tmp_path / "pbench" / "suite-forge-v0" / "x"
    shutil.copytree(r.dir("suite_main"), d)
    for fn, want in (
        (lambda m: m["pbench.dev"]["exam_split"]["gate_ids"].pop(), "gate"),
        (
            lambda m: m["pbench.dev"]["exam_split"].__setitem__("gate_ids_sha256", "0" * 64),
            "sha256",
        ),
        (lambda m: m["pbench.dev"].__setitem__("exam_split", None), "gate"),
    ):
        d2 = tmp_path / "f" / str(id(fn)) / "pbench" / "suite-forge-v0" / "x"
        shutil.copytree(d, d2)
        _tamper_measure(d2, fn)
        found = C.postcheck(d2, out=w.root)
        assert any(x.item == "pbench.exam_split_recheck" for x in found), (
            want,
            [(x.item, x.message) for x in found],
        )
        print(f"\n[음성 대조 잡힘] {found[0].item}: {found[0].message[:120]}")


def test_pb86_old_holdout_artifact_without_pbench_dev_still_passes_standalone_postcheck(tmp_path):
    """같은 계약 판의 옛 holdout 산출물은 measures.json 에 pbench.dev 가 없다 — 단독 재검사가 그 이름을 요구하면 안 된다."""
    from pmodel_core import manifest as mf
    from pmodel_pbench import checks as C

    base = {
        "tool": "pbench",
        "role": "suite_main",
        "contract_version": 5,
        "params": {},
        "tool_version": "0.1.0",
        "params_hash_excludes": [],
        "parents_in_run": {},
    }
    got = {}
    for cmd in ("holdout", "holdout_dev"):
        d = tmp_path / cmd
        d.mkdir()
        mf.write_resolved_config(d, body={**base, "command": cmd})
        got[cmd] = C.holdout_measure_names(d)
    assert "pbench.dev" not in got["holdout"] and "pbench.dev" in got["holdout_dev"]
    assert set(got["holdout_dev"]) - set(got["holdout"]) == {"pbench.dev"}
    assert "pbench.dev" not in C.measure_names_for(5)


# ═════════════════════════ PB-87 음성 대조(변이 소스) ═════════════════════════
def _neg_dev(tmp_path, edits, rows=None, *, want_item="pbench.exam_split_recheck", **kw):
    rows = rows or exam_rows(
        "polqa_v1",
        PLAN,
        SUBJECTS,
        same_stem=((10, 60), (22, 85), (41, 95), (11, 61), (12, 62), (13, 63), (14, 64)),
        **kw,
    )
    w = World(tmp_path, rows)
    good = w.run()
    assert good.rc == 0, good.log[-500:]
    bad = w.run(
        src=V.mutated_src(tmp_path, edits), outputs={k: v + "-mut" for k, v in NAMES.items()}
    )
    assert bad.rc == 1 and bad.err() == {"postcheck_failed"}, (
        "변이가 잡히지 않음",
        bad.rc,
        bad.log[-500:],
    )
    assert want_item in bad.items_failed(), bad.items_failed()
    assert not list((w.root / "pbench").glob("suite-tune-v0-mut/*/manifest.json")), (
        "실패했는데 manifest 가 쓰임"
    )
    print(f"\n[음성 대조 잡힘] {sorted(bad.items_failed())}")
    return bad


def test_neg_pb87_gate_items_leaking_into_the_suite_are_caught(tmp_path):
    _neg_dev(
        tmp_path,
        [
            (
                "devsuite.py",
                'kept = [it for it in items if side(it) != "gate"]',
                "kept = list(items)",
            )
        ],
    )


def test_neg_pb87_components_not_joined_by_the_same_stem_are_caught(tmp_path):
    _neg_dev(tmp_path, [("devsuite.py", 'if it["_qkey"] is not None:', "if False:")])


def test_neg_pb87_pool_overlapping_the_exam_is_caught(tmp_path):
    """풀 쪽에 시험 문항을 되돌려 겹치게 한 변이 — 겹침(pool_disjoint)과 재셈 모두 실패해야 한다."""
    _neg_dev(
        tmp_path,
        [
            (
                "devsuite.py",
                'suites["pool" if side(it) == "pool" else "main"].append(it)',
                'suites["main"].append(it)\n        if side(it) == "pool":\n            suites["pool"].append(it)',
            )
        ],
        want_item="pbench.pool_disjoint",
    )


def test_neg_pb87_per_year_quota_replaced_by_a_flat_share_is_caught(tmp_path):
    _neg_dev(
        tmp_path,
        [
            (
                "devsuite.py",
                "quota = apportion(dict(n_year), want)",
                "quota = dict.fromkeys(n_year, want // len(n_year))",
            )
        ],
    )


# ═════════════════════════ PB-88 선언 ═════════════════════════
def test_pb88_declaration_roles_by_command_and_compat_unchanged():
    from pmodel_core import config, spec

    t = tomllib.loads((REPO / "tools/pbench/tool.toml").read_text(encoding="utf-8"))
    assert t["tool"]["commands"] == ["ids", "holdout", "holdout_dev"]
    assert t["tool"]["contract_version"] == 5 and t["compat"] == {"compatible_from": 3}, (
        "기본 입력의 산출이 같아 판 올림·compat 변경 없음"
    )
    d = spec.load_tool(REPO / "tools/pbench/tool.toml")
    assert d.roles_for({}, command="ids") == ["id_registry"]
    assert d.roles_for({}, command="holdout") == ["suite_easy", "suite_main", "blocklist"], (
        "기존 holdout 의 출력 역할 불변"
    )
    assert d.roles_for({}, command="holdout_dev") == ["suite_main", "suite_pool", "blocklist"]
    ok = {"suite_main": "a", "suite_pool": "b", "blocklist": "c"}
    assert (
        config.check_run_outputs(
            d, {}, ok, command="holdout_dev", recipe="r", stage="s", run_id="x"
        )
        == []
    )
    assert config.check_run_outputs(
        d, {}, {**ok, "suite_easy": "e"}, command="holdout_dev", recipe="r", stage="s", run_id="x"
    )
    assert d.parents_for("suite_pool", {"external": "e", "registry": "r"}) == [
        {"role": "external", "content_id": "e"},
        {"role": "registry", "content_id": "r"},
    ]
    assert t["precheck"]["items"].count("params.dev_fields") == 1
    for name in (
        "inputs.external_registered",
        "inputs.dev_no_final_sources",
        "params.dev_fields",
        "params.exam_split_feasible",
    ):
        assert name in t["precheck"]["items"]
    pc = {x["role"]: x["postcheck"] for x in t["produces"]}
    assert {"pbench.pool_disjoint", "pbench.exam_split_recheck"} <= set(pc["suite_pool"]) & set(
        pc["suite_main"]
    )
    assert "pbench.dev" in t["measures"]["names"]


# ═════════════════════════ PB-91 기존 명령 바이트·키 불변 ═════════════════════════
def _old_env(tmp: Path) -> dict[str, str] | None:
    dst = tmp / "base"
    dst.mkdir(parents=True)
    p = subprocess.run(
        f"git -C {REPO} archive {BASE_REV} tools/pbench/src | tar -x -C {dst}",
        shell=True,
        capture_output=True,
        text=True,
        check=False,
    )
    if p.returncode != 0 or not (dst / "tools/pbench/src/pmodel_pbench").is_dir():
        return None
    net = REPO / "packages/pmodel-testing/src/pmodel_testing/netblock"
    parts = [str(dst / "tools/pbench/src"), str(net), *filter(None, [os.environ.get("PYTHONPATH")])]
    return {"PYTHONPATH": os.pathsep.join(parts)}


def _files(d: Path) -> dict[str, bytes]:
    skip = ("manifest.json", "measures.json")
    return {
        str(f.relative_to(d)): f.read_bytes()
        for f in sorted(d.rglob("*"))
        if f.is_file() and f.name not in skip and "logs" not in f.relative_to(d).parts
    }


def check_default_identity(tmp_path: Path, new_src: Path | None = None) -> None:
    """기본 입력(ids → derive → holdout v0)의 기존 산출 바이트·content_id·params 해시가 기준 커밋(holdout_dev 구현 직전)의 소스와 같고,
    spine 의 호환 판정(_compat_why)이 옛·새 성분을 「끝남(호환)」으로 본다. run_key 는 소스 지문이 들어 있어 소스를 고치면 바뀌는 것이 정상 —
    호환 판정은 그 성분을 건너뛰고 나머지(명령·params·입력·권리)가 같은지로 한다. new_src = 음성 대조용 변이 소스."""
    env = _old_env(tmp_path)
    if env is None:
        pytest.skip(f"기준 커밋 {BASE_REV} 의 pbench 를 꺼내지 못함(얕은 복제)")
    new_env = None
    if new_src is not None:
        net = REPO / "packages/pmodel-testing/src/pmodel_testing/netblock"
        new_env = {
            "PYTHONPATH": os.pathsep.join(
                [str(new_src), str(net), *filter(None, [os.environ.get("PYTHONPATH")])]
            )
        }
    sys.path.insert(0, str(REPO / "tests/vslice"))
    import vslice_lib as VL

    names = {k: VL.NAMES[k] for k in ("suite_easy", "suite_main", "blocklist")}
    res, outs = {}, {}
    for tag, e in (("old", env), ("new", new_env)):
        ch = VL.Chain(VL.mu.build(tmp_path / f"up_{tag}"))
        ids = VL.run_tool(
            "pbench",
            "ids",
            ch.ids_params(),
            out=ch.out,
            outputs={"id_registry": VL.NAMES["id_registry"]},
            run_id="ids",
            env=e,
        )
        assert ids.rc == 0, ids.log[-500:]
        ch.runs["ids"] = ids
        ho = VL.run_tool(
            "pbench", "holdout", ch.holdout_params(), out=ch.out, outputs=names, run_id="ho", env=e
        )
        assert ho.rc == 0, ho.log[-500:]
        res[tag] = {"id_registry": ids.need("id_registry"), **{r: ho.need(r) for r in names}}
        outs[tag] = ch.out
    for role in ("id_registry", *names):
        o, n = res["old"][role], res["new"][role]
        mo, mn = (json.loads((x / "manifest.json").read_text(encoding="utf-8")) for x in (o, n))
        assert mo["content_id"] == mn["content_id"], f"{role}: content_id 가 달라짐"
        assert mo["params_hash"] == mn["params_hash"], f"{role}: params 해시가 달라짐"
        assert _files(o) == _files(n), f"{role}: 산출 파일 바이트가 달라짐"
        assert mo["contract_version"] == mn["contract_version"] == 5
    from pmodel_core import runner, spec

    decl = spec.load_tool(REPO / "tools/pbench/tool.toml")
    comps = [
        {
            "contract_version": 5,
            "tool_version": "0.1.0",
            "source_digest": sd,
            "command": "holdout",
            "params": {"x": 1},
            "inputs": {},
        }
        for sd in ("old-digest", "new-digest")
    ]
    why = runner._compat_why(decl, comps[0], comps[1])
    assert why and why.startswith("끝남(호환"), why
    # 옛 소스가 만든 산출물(measures.json 에 pbench.dev 가 없음)을 지금 코드의 단독 재검사가 그대로 통과시킨다
    from pmodel_pbench import checks as C

    for role in ("suite_easy", "suite_main", "blocklist"):
        found = C.postcheck(res["old"][role], out=outs["old"])
        assert not found, (role, [(x.item, x.message) for x in found])
    # 새 측정 칸 pbench.dev 는 holdout_dev 의 measures.json 에만 있고 기존 명령의 측정 칸 집합은 그대로다
    mo = json.loads((res["old"]["suite_main"] / "measures.json").read_text(encoding="utf-8"))
    mn = json.loads((res["new"]["suite_main"] / "measures.json").read_text(encoding="utf-8"))
    assert set(mn) == set(mo), "다른 명령의 measures.json 에 새 칸이 생김(pbench.dev 는 holdout_dev 에서만)"


@pytest.mark.slow
def test_pb91_default_inputs_give_byte_identical_outputs_and_the_same_compat_class(tmp_path):
    check_default_identity(tmp_path)


@pytest.mark.slow
def test_neg_pb91_a_changed_default_is_caught_by_the_byte_comparison(tmp_path):
    """음성 대조: 기본 입력의 출력을 바꾸는 변이(easy 몫 기본값 0.5 → 0.2)를 새 소스로 심으면 바이트 대조가 잡는다."""
    src = V.mutated_src(
        tmp_path,
        [
            (
                "params.py",
                "easy_share: float = Field(default=0.5, ge=0.0, le=1.0, json_schema_extra=D_EASY)",
                "easy_share: float = Field(default=0.2, ge=0.0, le=1.0, json_schema_extra=D_EASY)",
            )
        ],
    )
    with pytest.raises(AssertionError) as e:
        check_default_identity(tmp_path / "neg", src)
    print(f"\n[음성 대조 잡힘] check_default_identity: {str(e.value).splitlines()[0][:200]}")
