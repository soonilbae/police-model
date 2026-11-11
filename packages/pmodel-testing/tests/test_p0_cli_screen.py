# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415, RUF001, T201 — 늦은 import, 한글 문자열, print 는 증거
"""P0 spine 2회차 ① — 사람용 화면 시나리오 검사(spine.md §5.11.1·§5.11.3 (f)·(h)·(h')·(j)·(k)·(l) 출력 쪽).

test-engineer(T1). 계약만 보고 썼다. 시나리오 = `pmodel_testing.cli_scenarios`(수용 시험의 상황 — 실행·실패·막힘·결정 대기·
권리 막힘·봉인 이미 엶·명령 줄 오류·모르는 명령)를 `--json` 없이, 그리고 같은 순서를 `--json` 으로 한 번 더(두 꼴 나란히).
금지 집합·문장 틀은 모두 문구 파일 `spec/cli_ko.toml` 에서 만든다(표가 넓어지면 검사도 넓어짐).
음성 대조(렌더러가 문제 코드를 냄→(h), 자리표시 오타→(f))는 `test_p0_negative_controls.py` 의 표(slow).
"""

from __future__ import annotations

import json
import re
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from pmodel_testing import cli_scenarios as S

# slow = tiny 저장소 종단(CLI 로 단계 실행) — 기본 실행에서 빠지고 전체 명령·CI 전체 잡에서 돈다
pytestmark = [pytest.mark.disable_socket, pytest.mark.slow]
KEYS = Path(__file__).resolve().parent / "fixtures/cli_json_keys/keys.json"

# 계약이 정한 끝 코드(§5.11 끝 코드 표·§5.11.4 명령별) — 시나리오마다
EXPECT_RC = {
    "A:실패(도구 중단)": 6,
    "A:status 실패": 0,
    "A:실행(이어서 함)": 0,
    "A:재사용": 0,
    "A:결정 대기 run": 0,
    "A:status 결정 대기": 0,
    "A:decide 목록": 0,
    "A:decide 결정": 0,
    "A:index": 0,
    "A:index --check": 0,
    "A:show 단계": 0,
    "A:show 산출물": 0,
    "A:show config": 0,
    "A:show gates": 0,
    "A:show access": 0,
    "A:명령 줄 오류(빠진 인자)": 2,
    "A:명령 줄 오류(정수 아님)": 2,
    "A:명령 줄 오류(모르는 인자)": 2,
    "A:모르는 명령": 2,
    "A:단계 이름 오타": 2,
    "A:표본 거부(봉인 단계)": 2,
    "A:봉인 결정 없음": 1,
    "A:decide 목록(함께 열기 번호 미리 채움)": 0,
    "A:봉인 열고 도구 중단": 6,
    "A:봉인 이미 엶 run": 8,
    "A:봉인 이미 엶 next": 8,
    "A:status 봉인 이미 엶": 0,
    "B:앞 단계가 먼저": 7,
    "B:status 처음": 0,
    "B:next 계획(터미널 아님)": 0,
    "B:status --stage": 0,
    "B:status --stage 오타": 2,
    "B:show 없는 대상": 2,
    "B:tool 파라미터 실패": 2,  # §5.18.1: 도구 입력·설정 오류는 6 이 아니라 2
    "C:권리 status": 0,
    "C:권리 run": 2,
    "C:권리 next": 2,
    "C:권리 decide 목록": 0,
    "C:권리 show 단계": 2,
    # 되돌림 1회차(§5.11.3 (h) 시나리오 보충·§5.11.6 ②④)
    "B:표본 꼴 틀림": 2,
    "D:끊긴 시도 status": 0,
    "D:끊긴 시도 show": 0,
    "D:끊긴 시도 next": 0,
    "E:pmodel.toml 없음 status": 2,
    "E:pmodel.toml 없음 run": 2,
    # 되돌림 2회차(§5.11.6 ⑨ — 갈래·틀린 결정 번호·항목 없는 --choose, 누출 시나리오 승격 거부 R4·함께 열기 번호 틀림 R5)
    "E:PMODEL_CONFIG 없는 파일": 2,
    "F:사전 점검(실행 직전 알림)": 0,
    "F:승격 거부": 1,
    "F:틀린 위험 감수 번호": 2,
    "F:틀린 봉인 열기 번호": 1,
    "F:항목 없는 --choose": 2,
    "F:함께 열기 번호 틀림": 2,
}
# §5.11.6 ④ 「고친 한 줄」 — 사용자 입력 문제 shot(다음 명령이 비지 않고 낸 줄과 다름, (n))
INPUT_SHOTS = (
    "A:명령 줄 오류(빠진 인자)",
    "A:명령 줄 오류(정수 아님)",
    "A:명령 줄 오류(모르는 인자)",
    "A:모르는 명령",
    "A:단계 이름 오타",
    "A:표본 거부(봉인 단계)",
    "B:status --stage 오타",
    "B:show 없는 대상",
    "B:표본 꼴 틀림",
    "F:항목 없는 --choose",
)
ARGPARSE_SHOTS = (
    "A:명령 줄 오류(빠진 인자)",
    "A:명령 줄 오류(정수 아님)",
    "A:명령 줄 오류(모르는 인자)",
    "A:모르는 명령",
)


@pytest.fixture(scope="module")
def text() -> dict:
    import pmodel_core

    return tomllib.loads(
        (Path(pmodel_core.__file__).resolve().parent / "spec/cli_ko.toml").read_text(
            encoding="utf-8"
        )
    )


@pytest.fixture(scope="module")
def shots(tmp_path_factory) -> dict[str, dict[str, S.Shot]]:
    base = tmp_path_factory.mktemp("t1_cli_screen")
    with ThreadPoolExecutor(2) as ex:
        h = ex.submit(S.run_all, base / "human", as_json=False)
        j = ex.submit(S.run_all, base / "json", as_json=True)
        out = {
            "human": {f"{s.repo}:{s.name}": s for s in h.result()},
            "json": {f"{s.repo}:{s.name}": s for s in j.result()},
        }
    assert set(out["human"]) == set(EXPECT_RC) == set(out["json"]), sorted(
        set(out["human"]) ^ set(EXPECT_RC)
    )
    return out


def _human(shots) -> list[S.Shot]:
    return list(shots["human"].values())


def _prefix(tmpl: str) -> str:
    """틀의 첫 자리표시 앞 글자(줄머리 비교용, 앞 공백 뺌)."""
    return tmpl.split("{", 1)[0].strip()


def _rx(tmpl: str) -> re.Pattern:
    """틀 → 줄 전체 정규식(자리표시마다 이름 붙은 무리)."""
    parts = re.split(r"(\{[^}]*\})", tmpl)
    seen: set[str] = set()
    out = []
    for p in parts:
        if p.startswith("{") and p.endswith("}"):
            n = re.sub(r"\W", "_", p[1:-1]) or "x"
            out.append(f"(?P<{n}>.*?)" if n not in seen else ".*?")
            seen.add(n)
        else:
            out.append(re.escape(p))
    return re.compile("^" + "".join(out) + "$")


# ── 끝 코드(계약 표) — 두 꼴이 같음 ──────────────────────────────────────────


def test_scenario_exit_codes_match_contract(shots):
    bad = []
    for k, want in EXPECT_RC.items():
        h, j = shots["human"][k], shots["json"][k]
        if h.rc != want or j.rc != want:
            bad.append(f"{k}: 사람용 {h.rc} · --json {j.rc} · 계약 {want}")
    print("시나리오 끝 코드:", {k: shots["human"][k].rc for k in EXPECT_RC})
    assert bad == [], "\n".join(bad)


def test_scenario_no_traceback(shots):
    bad = [
        str(s)
        for s in [*shots["human"].values(), *shots["json"].values()]
        if "Traceback" in s.stdout + s.stderr
    ]
    assert bad == [], bad[:2]


# ── (f) 채우지 않은 자리표시 ─────────────────────────────────────────────────


def test_f_no_unfilled_placeholder(shots):
    bad = [
        f"{s.repo}:{s.name}: " + next(ln for ln in s.stdout.splitlines() if "<?" in ln)
        for s in _human(shots)
        if "<?" in s.stdout
    ]
    assert bad == [], bad


# ── (h) 누출 검사 ────────────────────────────────────────────────────────────

_CMD = re.compile(r"pmodel(?:\s+[^\s가-힣()「」]+)*")
_PATH = re.compile(r"\S*/\S*|[\w.\-]+\.(?:yaml|yml|toml|jsonl|json|py|md|txt|db|log)\b")


#: 「한국어(키)」 꼴로만 내는 키(§5.11.3 (h) 되돌림 1회차 — tier 의 final_aux·final_heldout, decision_kind 의 open_sealed·gate_change,
#: alias 의 gate_passed). 일반 낱말과 겹치는 easy·main·approved 는 넣지 않음. 괄호 안 「(키)」 는 허용.
PAREN_ONLY = (
    ("tier", ("final_aux", "final_heldout")),
    ("decision_kind", ("open_sealed", "gate_change")),
    ("alias", ("gate_passed",)),
)


def _paren_only(text: dict) -> set[str]:
    out = set()
    for table, keys in PAREN_ONLY:
        missing = [k for k in keys if k not in text["name"][table]]
        assert not missing, f"[name.{table}] 에 {missing} 가 없다(금지 집합은 표에서 만듦)"
        out |= set(keys)
    return out


def _forbidden(text: dict) -> tuple[set[str], tuple[str, ...]]:
    words = set(text.get("problem") or {}) | set(text.get("alert") or {})
    for t in ("stage_state", "run_state", "executor_state", "outcome"):
        words |= set(text["name"][t])
    return words | _paren_only(text), (
        "content_id",
        "run_key",
        "gate_version",
        "error_type",
        "merkle:sha256:",
        "Traceback",
    )


def _screen_part(s: S.Shot, text: dict) -> list[str]:
    """`show` 는 본문(키를 남기는 명령 — ①의 예외)을 빼고 알림·문제·맺음·다음 명령부터."""
    lines = s.stdout.splitlines()
    if s.command != "show":
        return lines
    heads = (
        _prefix(text["screen"]["alerts_head"]),
        _prefix(text["screen"]["problem_title"]),
        _prefix(text["screen"]["result"]),
        text["screen"]["next_head"],
    )
    i = next((n for n, ln in enumerate(lines) if ln.strip().startswith(heads)), len(lines))
    return lines[i:]


def leaks(s: S.Shot, text: dict) -> list[str]:
    """사람용 출력에서 금지 낱말·표기(명령 줄·경로 안은 뺌). 양성 시험과 음성 대조가 같은 함수."""
    words, lits = _forbidden(text)
    wrx = re.compile(
        r"(?<![A-Za-z0-9_])("
        + "|".join(sorted(map(re.escape, words), key=len, reverse=True))
        + r")(?![A-Za-z0-9_])"
    )
    out = []
    for ln in [*_screen_part(s, text), *s.stderr.splitlines()]:
        if ln.lstrip().startswith("{"):
            out.append(f"줄머리 {{: {ln.strip()[:80]}")
        bare = _PATH.sub(" ", _CMD.sub(" ", ln))
        for k in _paren_only(text):  # 「한국어(키)」 의 괄호 안은 허용
            bare = bare.replace(f"({k})", " ")
        out += [f"{m.group(1)!r}: {ln.strip()[:100]}" for m in wrx.finditer(bare)]
        out += [f"{x!r}: {ln.strip()[:100]}" for x in lits if x in ln]
        out += [
            f"'None': {ln.strip()[:100]}"
            for _ in re.finditer(r"(?<![A-Za-z0-9_])None(?![A-Za-z0-9_])", bare)
        ]
    return out


def test_h_no_internal_keys_on_screen(shots, text):
    bad = {f"{s.repo}:{s.name}": leaks(s, text) for s in _human(shots)}
    bad = {k: v for k, v in bad.items() if v}
    print("(h) 누출:", sum(map(len, bad.values())), "건")
    assert bad == {}, json.dumps(bad, ensure_ascii=False, indent=1)[:4000]


def test_h_leak_detector_catches_planted_code(text):
    """검출기 자체 — 심은 문제 코드·상태 키·필드 이름·JSON 덩이는 잡고, 명령 줄·경로 안의 글자는 놓아준다."""

    def shot(out: str, cmd: str = "run") -> S.Shot:
        return S.Shot("X", "심음", [cmd], 2, out, "")

    assert leaks(shot("[문제] 무엇 [rights_purpose_blocked] 이다"), text)
    assert leaks(shot("  make: blocked"), text)
    assert leaks(shot("판 content_id 다름"), text)
    assert leaks(shot('{"a": 1}'), text)
    assert leaks(shot("값 None"), text)
    assert leaks(shot("판정: PASS"), text)
    assert not leaks(shot("  pmodel run make --run easy"), text)
    assert not leaks(shot("  고칠 곳: recipes/tiny/ledger/decisions.jsonl:3"), text)
    assert not leaks(shot("sources.toml 의 pending_human_decision 을 false 로"), text)
    assert not leaks(shot("  content: 1\n  state: done", "show"), text)  # show 본문은 뺌
    assert leaks(shot("pilot 의 final_aux 문항을 열 open_sealed 결정이 없다"), text)
    assert leaks(shot("stub-a/items-easy 의 gate_passed 판"), text)
    assert not leaks(
        shot(
            "최종 보조 봉인 시험(최종 평가 때 한 번만)(final_aux) · 봉인 시험 열기(open_sealed) 결정"
        ),
        text,
    )
    assert not leaks(
        shot("  pmodel run pilot --open-sealed R-1a2b3c4d · art://stub-a/items-gate@gate_passed"),
        text,
    )


# ── (h') 실행 장소는 구조로 ──────────────────────────────────────────────────


def test_h2_next_plan_executor_column_is_korean_name(shots, text):
    s = shots["human"]["B:next 계획(터미널 아님)"]
    rx = _rx(text["screen"]["next"]["plan_run"])
    rows = [m for ln in s.stdout.splitlines() if (m := rx.match(ln))]
    print("(h') 계획 줄:", [m.group("executor") for m in rows])
    assert rows, f"계획 줄([screen.next].plan_run 꼴)이 없다\n{s}"
    names = set(text["name"]["executor"].values())
    assert {m.group("executor") for m in rows} <= names, (
        [m.group("executor") for m in rows],
        names,
    )
    assert text["screen"]["next"]["not_tty"] in s.stdout, "터미널 아님 줄이 없다"
    assert _rx(text["screen"]["next"]["head"]).match(
        next(
            (
                ln
                for ln in s.stdout.splitlines()
                if ln.startswith(_prefix(text["screen"]["next"]["head"]))
            ),
            "",
        )
    ), "next 머리 줄이 없다"


# ── (k) 문제 블록 세 머리·맺음 줄 ────────────────────────────────────────────


def blocks(s: S.Shot, text: dict) -> tuple[list[dict], list[str], list[str]]:
    """(문제 블록[{title, what, why, todo}], 맺음 줄들, 다음 명령 줄들) — 양성·음성이 같은 함수."""
    sc = text["screen"]
    t_rx, res_p = _rx(sc["problem_title"]), _prefix(sc["result"])
    heads = {
        "what": _prefix(sc["problem_what"]),
        "why": _prefix(sc["problem_why"]),
        "todo": _prefix(sc["problem_todo"]),
    }
    out, results, nxt, cur, in_next = [], [], [], None, False
    for ln in s.stdout.splitlines():
        if in_next:
            nxt.append(ln)
            continue
        if (m := t_rx.match(ln)) is not None:
            cur = {"title": m.group("what"), "what": 0, "why": 0, "todo": 0}
            out.append(cur)
            continue
        st = ln.strip()
        if st.startswith(res_p):
            results.append(st)
            cur = None
        elif st == sc["next_head"].strip():
            in_next, cur = True, None
        elif cur is not None:
            for k, p in heads.items():
                if st.startswith(p):
                    cur[k] += 1
    return out, results, nxt


def test_k_problem_blocks_and_result_line(shots, text):
    from test_p0_cli_text import _exit_codes

    ex = _exit_codes()
    bad = []
    for s in _human(shots):
        k = f"{s.repo}:{s.name}"
        bs, results, nxt = blocks(s, text)
        e = text["exit"].get(str(s.rc), {})
        if s.rc != 0:
            want = (
                text["screen"]["result"]
                .format(name=e.get("name"), todo=e.get("todo"), code=s.rc)
                .strip()
            )
            if results != [want]:
                bad.append(f"{k}: 맺음 줄 {results} ≠ [{want!r}]")
            if not bs:
                bad.append(f"{k}: 끝 코드 {s.rc} 인데 문제 블록이 없다")
            elif bs[0]["title"] not in {
                text["problem"][c]["what"] for c in ex[s.rc] if c in text["problem"]
            } | {e.get("name")} | {
                v["what"]
                for c in ex[s.rc]
                for v in (text["problem"].get(c) or {}).values()
                if isinstance(v, dict) and "what" in v
            }:
                bad.append(
                    f"{k}: 첫 블록 표제 {bs[0]['title']!r} 가 끝 코드 {s.rc} 의 문제 코드들의 what 이 아님"
                )
            if text["screen"]["json_hint"] not in s.stdout:
                bad.append(f"{k}: 문제가 있는데 json_hint 줄이 없다")
        elif results:
            bad.append(f"{k}: 끝 코드 0 인데 맺음 줄 {results}")
        for b in bs:
            miss = [h for h in ("what", "why", "todo") if b[h] < 1]
            if miss:
                bad.append(f"{k}: 블록 {b['title']!r} 에 머리 {miss} 없음")
        titles = [b["title"] for b in bs]
        if len(titles) != len(set(titles)):
            bad.append(f"{k}: 같은 표제의 블록이 둘 이상 {titles}")
        if nxt and any(
            not ln.startswith(_prefix(text["screen"]["next_item"]) or " ") or not ln.strip()
            for ln in nxt
        ):
            bad.append(f"{k}: 다음 명령 머리 뒤에 다음 명령이 아닌 줄 {nxt}")
    assert bad == [], "\n".join(bad)


def test_k_result_line_before_next_and_next_last(shots, text):
    """⑤ 순서: … → 맺음 줄 → 다음 명령 목록(화면의 마지막 줄은 다음 명령)."""
    bad = []
    for s in _human(shots):
        lines = [ln for ln in s.stdout.splitlines() if ln.strip()]
        r = [
            i
            for i, ln in enumerate(lines)
            if ln.strip().startswith(_prefix(text["screen"]["result"]))
        ]
        n = [i for i, ln in enumerate(lines) if ln.strip() == text["screen"]["next_head"].strip()]
        if r and n and r[-1] > n[0]:
            bad.append(f"{s.repo}:{s.name}: 맺음 줄이 다음 명령 뒤")
    assert bad == [], bad


# ── (l) 출력 쪽 — 「같은 명령」이 화면에 남지 않음 ───────────────────────────


def _same_fragments(text: dict) -> list[str]:
    out = []

    def walk(v):
        if isinstance(v, str):
            out.extend(p for p in re.split(r"\{[^}]*\}", v) if "같은 명령" in p)
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    walk(text)
    return sorted(set(out), key=len, reverse=True)


def test_l_same_command_rendered_as_command_line(shots, text):
    frags = _same_fragments(text)
    bad = []
    for s in _human(shots):
        rest = s.stdout
        for f in frags:
            rest = rest.replace(f, " ")
        bad += [f"{s.repo}:{s.name}: {ln.strip()}" for ln in rest.splitlines() if "같은 명령" in ln]
    assert bad == [], "\n".join(bad)


def _next_lines(s: S.Shot, text: dict) -> list[str]:
    return [ln.strip() for ln in blocks(s, text)[2]]


def test_l_same_command_is_the_users_argv(shots, text):
    """「같은 명령」 = 낸 명령 줄(`--json` 뺌), 「옵션 없이 같은 명령」 = 거기서 --sample·--limit 도 뺌(§5.11.1 ⑥)."""
    fail = _next_lines(shots["human"]["A:실패(도구 중단)"], text)
    assert "pmodel run make --run easy" in fail, fail
    smp = _next_lines(shots["human"]["A:표본 거부(봉인 단계)"], text)
    # 되돌림 1회차(§5.11.6 ④): 열 결정이 없는 봉인 단계 표본 요청의 다음 명령 = pmodel decide(옛 기대: 옵션 없이 같은 명령 → pmodel run pilot)
    assert "pmodel decide" in smp and not any("--limit" in x for x in smp), smp
    js = shots["json"]["A:표본 거부(봉인 단계)"].doc or {}
    assert "--json" not in " ".join(_next_lines(shots["human"]["A:실패(도구 중단)"], text))
    assert js.get("problems"), js


# ── ⑧ 명령별 본문(꼴) ───────────────────────────────────────────────────────


def test_body_status_lists_every_stage_with_korean_state(shots, text):
    st = text["screen"]["status"]
    for k in ("A:status 결정 대기", "B:status 처음", "C:권리 status"):
        s, j = shots["human"][k], shots["json"][k].doc or {}
        stages = [(x["stage"], x["state"]) for x in ((j.get("result") or {}).get("stages") or [])]
        assert len(stages) == 5, (k, stages)
        head = _rx(st["head"])
        assert any(head.match(ln) for ln in s.stdout.splitlines()), f"{k}: status 머리 줄 없음\n{s}"
        for stage, state in stages:
            rows = {st["row"].format(stage=stage, state=text["name"]["stage_state"][state])}
            if state == "blocked":
                rows = {
                    ln
                    for ln in s.stdout.splitlines()
                    if _rx(st["row_blocked"]).match(ln) and ln.strip().startswith(f"{stage}:")
                }
            assert rows & set(s.stdout.splitlines()), f"{k}: 단계 {stage}({state}) 줄이 없다\n{s}"


def test_body_run_rows(shots, text):
    s = shots["human"]["A:실행(이어서 함)"]
    assert text["screen"]["run"]["head"].format(stage="make", n=4) in s.stdout, s
    j = shots["json"]["A:재사용"].doc or {}
    states = {r["state"] for r in (j.get("result") or {}).get("runs") or []}
    h = shots["human"]["A:재사용"].stdout
    assert all(text["name"]["run_state"][x] in h for x in states), (states, h)


def test_body_decide_list(shots, text):
    s = shots["human"]["A:decide 목록"]
    j = shots["json"]["A:decide 목록"].doc or {}
    n = len((j.get("result") or {}).get("items") or [])
    assert n >= 1 and text["screen"]["decide"]["head"].format(n=n) in s.stdout, s
    assert text["screen"]["decide"]["not_tty"] in s.stdout
    ids = [i["id"] for i in j["result"]["items"]]
    assert all(f"[{i}]" in s.stdout for i in ids), (ids, s.stdout)
    d = shots["human"]["A:decide 결정"]
    assert _prefix(text["screen"]["decide"]["decided"]) in d.stdout and re.search(
        r"R-[0-9a-f]{8}", d.stdout
    ), d


def test_argparse_errors_are_korean_on_stdout(shots, text):
    """⑨ 명령 줄 해석 오류: 영어 usage 없음·표준 출력·input_invalid 블록·다음 명령 `pmodel <명령> --help`."""
    for k in ARGPARSE_SHOTS:
        s, j = shots["human"][k], shots["json"][k]
        assert (
            "usage:" not in (s.stdout + s.stderr).lower()
            and "error:" not in (s.stdout + s.stderr).lower()
        ), s
        assert text["problem"]["input_invalid"]["what"] in s.stdout, s
        assert (
            j.doc is not None
            and j.doc.get("problems")
            and j.doc["problems"][0]["code"] == "input_invalid"
        ), j
    nl = _next_lines(shots["human"]["A:명령 줄 오류(빠진 인자)"], text)
    assert "pmodel run --help" in nl, nl
    assert (shots["json"]["A:명령 줄 오류(빠진 인자)"].doc or {}).get("command") == "run"
    assert (shots["json"]["A:모르는 명령"].doc or {}).get("command") is None
    assert "pmodel status" in shots["human"]["A:모르는 명령"].stdout  # 가까운 명령 제안
    j = shots["json"]["A:명령 줄 오류(정수 아님)"].doc or {}
    assert (
        text["argparse"]["invalid int value"] in json.dumps(j, ensure_ascii=False)
        or text["argparse"]["invalid int value"]
        in shots["human"]["A:명령 줄 오류(정수 아님)"].stdout
    )


# ── (j) --json 키 집합 불변 ──────────────────────────────────────────────────

TOP = {"schema", "command", "ok", "exit_code", "result", "problems", "alerts", "next"}
PROB = {"code", "message", "where", "next"}


def test_j_json_top_and_problem_shape(shots):
    bad = []
    for k, s in shots["json"].items():
        d = s.doc
        if d is None:
            bad.append(f"{k}: --json 인데 JSON 이 아님\n{s.stdout[:300]}")
            continue
        if set(d) != TOP:
            bad.append(f"{k}: 맨 위 키 {sorted(d)}")
        if (
            d.get("schema") != "pmodel.cli/1"
            or d.get("exit_code") != s.rc
            or d.get("ok") != (s.rc == 0)
        ):
            bad.append(
                f"{k}: schema/exit_code/ok 어긋남 {d.get('schema')} {d.get('exit_code')} {d.get('ok')} rc={s.rc}"
            )
        for p in [*(d.get("problems") or []), *(d.get("alerts") or [])]:
            if set(p) != PROB:
                bad.append(f"{k}: 문제·알림 키 {sorted(p)}")
    assert bad == [], "\n".join(bad)


def test_j_json_key_paths_unchanged_per_command(shots):
    base = json.loads(KEYS.read_text(encoding="utf-8"))["commands"]
    generic = {
        "schema",
        "command",
        "ok",
        "exit_code",
        "result",
        "problems",
        "alerts",
        "next",
        *(f"problems[].{x}" for x in PROB),
        *(f"alerts[].{x}" for x in PROB),
    }
    now: dict[str, set[str]] = {}
    for s in shots["json"].values():
        if s.doc is not None:
            now.setdefault(str(s.doc.get("command")), set()).update(S.key_paths(s.doc))
    bad = []
    for c, ks in now.items():
        extra = ks - set(base.get(c, ())) - generic
        if extra:
            bad.append(f"{c}: 새 키 {sorted(extra)}")
    for c, ks in base.items():
        gone = (
            set(ks) - now.get(c, set()) - generic
        )  # 문제·알림 항목 키는 test_j_json_top_and_problem_shape 가 늘 봄(§5.11.4 로 문제가 빈 shot 이 생김)
        if gone:
            bad.append(f"{c}: 없어진 키 {sorted(gone)}")
    print("(j) 명령별 키 경로 수:", {c: len(v) for c, v in now.items()})
    assert bad == [], "\n".join(bad)


# ── (n) 고친 한 줄 — 다음 명령이 비지 않고 낸 줄과 다름(§5.11.6 ④) ──────────────


def fixed_line_problems(s: S.Shot, nxt: list[str]) -> list[str]:
    """양성·음성이 같은 함수: 다음 명령이 비었거나 낸 줄을 그대로 되풀이하면 그 이유."""
    issued = " ".join(["pmodel", *s.argv])
    if not nxt:
        return ["다음 명령이 비었다"]
    return [f"낸 줄을 되풀이: {x}" for x in nxt if x.strip() == issued]


def test_n_input_problems_offer_fixed_line(shots, text):
    bad = {}
    for k in INPUT_SHOTS:
        h = shots["human"][k]
        why = fixed_line_problems(
            h, _next_lines(h, text)
        )  # 화면의 「다음 명령」(「같은 명령」을 낸 줄로 바꾼 뒤) — --json 값은 원문
        if why:
            bad[k] = why
    nx = {k: _next_lines(shots["human"][k], text) for k in INPUT_SHOTS}
    print("(n) 다음 명령:", nx)
    assert bad == {}, bad
    assert "pmodel run make --sample files:1" in nx["B:표본 꼴 틀림"], nx[
        "B:표본 꼴 틀림"
    ]  # 틀린 값을 받는 꼴의 예로 바꾼 줄
    assert "pmodel run make" in nx["A:단계 이름 오타"], nx["A:단계 이름 오타"]
    assert "pmodel status --stage make" in nx["B:status --stage 오타"], nx["B:status --stage 오타"]
    assert not any("<명령>" in x for v in nx.values() for x in v), nx


def test_n_detector_catches_echo_and_empty():
    sh = S.Shot("X", "심음", ["run", "mkae"], 2, "", "")
    assert fixed_line_problems(sh, []) and fixed_line_problems(sh, ["pmodel run mkae"])
    assert fixed_line_problems(sh, ["pmodel run make"]) == []


# ── pmodel.toml 없음(§5.11.6 ②) ───────────────────────────────────────────


def test_settings_missing_first_screen(shots, text):
    for k in ("E:pmodel.toml 없음 status", "E:pmodel.toml 없음 run"):
        h, j = shots["human"][k], shots["json"][k]
        assert j.doc is not None and [p["code"] for p in j.doc["problems"]][:1] == [
            "settings_missing"
        ], j
        p = j.doc["problems"][0]
        assert p["message"].startswith("경로를 정할 수 없다") and "env " not in p["message"], (
            p
        )  # 기존 시험이 잡는 머리·「env X」 꼴 금지
        assert p["where"], p
        bs = blocks(h, text)[0]
        assert bs and bs[0]["title"] == text["problem"]["settings_missing"]["what"], (
            h
        )  # 화면 머리 「pmodel.toml 이 없습니다」
        todo = next(ln for ln in h.stdout.splitlines() if ln.strip().startswith("다음에 무엇을:"))
        assert "cp pmodel.toml.example pmodel.toml" in todo, todo


# ── 끊긴 시도(rc 파일 없는 attempt) ─────────────────────────────────────────


def test_interrupted_attempt_reason_has_no_internal_notation(shots):
    j = shots["json"]["D:끊긴 시도 status"].doc or {}
    mk = next(x for x in j["result"]["stages"] if x["stage"] == "make")
    easy = next(r for r in mk["runs"] if r["run_id"] == "easy")
    print("끊긴 시도:", easy)
    assert easy["state"] == "failed", easy
    assert "None" not in easy["reason"] and "attempt" not in easy["reason"], (
        easy
    )  # §5.11.6 ① 3 — 「시도 N … 끊김」 꼴
    assert "끊김" in easy["reason"], easy


# ── 문구 갈래 화면(되돌림 2회차, §5.11.6 ⑨) ─────────────────────────────────────


def test_variant_decision_number_on_command_line(shots, text):
    """명령 줄의 틀린 위험 감수 번호 = decision_invalid 그대로·갈래 ref 문구 — 장부 손상 문구(「고칠 곳의 줄을 고친 뒤」)가 아님."""
    h, j = shots["human"]["F:틀린 위험 감수 번호"], shots["json"]["F:틀린 위험 감수 번호"]
    assert [p["code"] for p in (j.doc or {}).get("problems") or []][:1] == ["decision_invalid"], j
    assert (
        text["problem"]["decision_invalid"]["what"] not in h.stdout
        and "고칠 곳의 줄을 고친 뒤" not in h.stdout
    ), f"장부 손상 문구가 나옴(갈래 ref 가 아님)\n{h}"
    assert "decisions.jsonl" not in h.stdout, h
    bs = blocks(h, text)[0]
    assert bs and bs[0]["title"] == (text["problem"]["decision_invalid"].get("ref") or {}).get(
        "what"
    ), h


def test_open_sealed_wrong_number_is_sealed_decision_missing(shots, text):
    h, j = shots["human"]["F:틀린 봉인 열기 번호"], shots["json"]["F:틀린 봉인 열기 번호"]
    p = ((j.doc or {}).get("problems") or [{}])[0]
    assert (
        j.rc == 1
        and p.get("code") == "sealed_decision_missing"
        and p.get("where") == "명령 줄(--open-sealed)"
    ), j
    at = text["problem"]["sealed_decision_missing"]["at"]
    assert at == "확인할 곳" and f"{at}: 명령 줄(--open-sealed)" in h.stdout, h


def test_pmodel_config_missing_file_head(shots, text):
    h, j = shots["human"]["E:PMODEL_CONFIG 없는 파일"], shots["json"]["E:PMODEL_CONFIG 없는 파일"]
    assert [p["code"] for p in (j.doc or {}).get("problems") or []][:1] == ["config_invalid"], j
    want = text["problem"]["config_invalid"]["env"]["what"]
    assert "PMODEL_CONFIG" in want and want.startswith(
        "환경 변수 PMODEL_CONFIG 가 가리키는 설정 파일이 없습니다"
    ), want
    bs = blocks(h, text)[0]
    assert bs and bs[0]["title"] == want, h


def test_choose_without_item_is_input_invalid(shots, text):
    j = shots["json"]["F:항목 없는 --choose"]
    assert [p["code"] for p in (j.doc or {}).get("problems") or []][:1] == ["input_invalid"], j
    assert "pmodel decide" in _next_lines(shots["human"]["F:항목 없는 --choose"], text)


def _alert_whats(text: dict, code: str) -> tuple[str, str]:
    a = text["alert"][code]
    return a["what"], a["plan"]["what"]


def test_pilot_missing_tense_plan_vs_run(shots, text):
    """터미널 아닐 때 next(계획만) = 갈래 plan 의 「이 계획대로 실행하면 …」, 실행 직전(사전 점검) = 갈래 없는 문구."""
    base, plan = _alert_whats(text, "pilot_missing")
    nx = shots["human"]["B:next 계획(터미널 아님)"]
    assert plan in nx.stdout and base not in nx.stdout, nx
    assert plan.startswith("이 계획대로 실행하면"), plan
    pre_j = shots["json"]["F:사전 점검(실행 직전 알림)"]
    if "pilot_missing" in [a["code"] for a in (pre_j.doc or {}).get("alerts") or []]:
        pre = shots["human"]["F:사전 점검(실행 직전 알림)"]
        assert base in pre.stdout and plan not in pre.stdout, pre
    else:
        pytest.fail(
            f"사전 점검(--precheck-only)에 pilot_missing 알림이 없다(§5.11.6 ⑥ — 실행 전 화면): {pre_j.doc}"
        )
