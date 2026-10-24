# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: RUF001, PLC0415, T201, N806 — 한글 문자열, 늦은 import, print 는 음성 대조 출력 증거
"""P0 spine 수용 시험 — 단위 쪽(docs/tools/spine.md §5.14 A05·A14·A18·A19·A20·A23·A27). test-engineer(S2-T), 구현과 분리.

항목마다 음성 대조를 같은 파일에 둔다: 시험이 쓰는 판정 도우미에 일부러 깨뜨린 입력·대역을 넣어 「실패」가 나는지 본다.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import signal
import subprocess
import sys
import threading
import time
import unicodedata
from pathlib import Path

import pytest

PKG = Path(__file__).resolve().parents[1]
SRC = PKG / "src" / "pmodel_core"
REPO = PKG.parents[1]
STUB_A_SRC = REPO / "packages/pmodel-testing/stubs/stub-a/src"

pytestmark = pytest.mark.disable_socket


# ── A27 기존 산출물 불변(§5.0) ─────────────────────────────────────────────
#: 이 회차 시작 때 값(2026-10-22 14:3x, test-engineer 가 잰 값 — S2-A 진행 기록의 시작 값과 같음).
FROZEN_SHA256 = {
    "manifest.py": "2f0b2201b2736ceedd8e92901b976689371242cb65d89884f04b259f094818d0",
    "keyindex.py": "2f56987209de5539f2dcc4fbc8beaf7c33ba7ceff8cd16a837846a93f393416a",
}


def frozen_file_problems(src_dir: Path) -> list[str]:
    out = []
    for name, want in FROZEN_SHA256.items():
        got = hashlib.sha256((src_dir / name).read_bytes()).hexdigest()
        if got != want:
            out.append(
                f"{name}: sha256 {got} ≠ 고정값 {want} — §5.0 위반(ingest 산출물 26개 캐시 미적중)"
            )
    return out


def test_a27_manifest_keyindex_bytes_unchanged():
    from pmodel_core import manifest as M

    assert frozen_file_problems(SRC) == []
    assert (
        frozen_file_problems(Path(M.__file__).resolve().parent) == []
    )  # 실제로 import 되는 사본도(설치본·PYTHONPATH)
    assert M.MANIFEST_RULES_VERSION == 7


def test_a27_vendored_copies_identical():
    sys.path.insert(0, str(REPO / "packages/pmodel-testing/src"))
    from pmodel_testing import vendor

    copies = vendor.find_vendored(REPO)
    assert copies, "vendored 사본이 하나도 없다(ingest _vendor) — 검사 대상 0 개는 통과가 아님"
    probs = [p for c in copies for p in vendor.check_vendored(c, REPO)]
    assert probs == [], probs


def test_a27_negative_blank_line_detected(tmp_path):
    for name in FROZEN_SHA256:
        d = tmp_path / name.replace(".", "_")
        d.mkdir()
        for n in FROZEN_SHA256:
            (d / n).write_bytes((SRC / n).read_bytes())
        (d / name).write_bytes((SRC / name).read_bytes() + b"\n")
        got = frozen_file_problems(d)
        print(f"음성 대조 A27[{name} 에 빈 줄]:", got)
        assert len(got) == 1 and got[0].startswith(name)


# ── A23 결정 장부 ─────────────────────────────────────────────────────────


def _row(**kw):
    from pmodel_core import decisions as D

    r = {
        "date": "2026-10-22",
        "ts": "2026-10-22T00:00:00+00:00",
        "scope": "run",
        "kind": "approve",
        "decision": "승인",
        "evidence": "시험",
        "approved_by": "tester",
        "refs": {"content_id": "merkle:sha256:" + "a" * 64},
    }
    r.update(kw)
    return {"id": D.derive_id(r), **r}


def _write_ledger(recipe_dir: Path, rows: list) -> None:
    p = recipe_dir / "ledger" / "decisions.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        "".join(
            (r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)) + "\n" for r in rows
        ),
        encoding="utf-8",
    )


def _skipping_loader(recipe_dir: Path) -> list[dict]:
    """음성 대조 대역: 깨진 줄을 건너뛰는 장부 읽기(v1 decisions.py 가 막은 동작)."""
    from pmodel_core import decisions as D

    out = []
    for line in (recipe_dir / D.LEDGER).read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not D._row_problems(row):
            out.append(row)
    return out


BAD_LEDGERS = {
    "id 중복": lambda: [_row(), _row()],
    "모르는 필드": lambda: [{**_row(), "comment": "x"}],
    "approved_by 빠짐": lambda: [{k: v for k, v in _row().items() if k != "approved_by"}],
    "없는 supersedes": lambda: [_row(supersedes="R-deadbeef")],
    "깨진 JSON 줄": lambda: [_row(), "{깨진 줄"],
}


@pytest.mark.parametrize("label", list(BAD_LEDGERS))
def test_a23_bad_ledger_raises(tmp_path, label):
    from pmodel_core import decisions as D

    rows = BAD_LEDGERS[label]()
    if (
        label == "없는 supersedes"
    ):  # supersedes 를 넣은 뒤 id 를 다시 파생(id 불일치가 아니라 supersedes 로 걸리게)
        r = {k: v for k, v in rows[0].items() if k != "id"}
        rows = [{"id": D.derive_id(r), **r}]
    _write_ledger(tmp_path, rows)
    with pytest.raises(D.DecisionError) as ei:
        D.load(tmp_path)
    assert ei.value.code == "decision_invalid"
    print(f"A23[{label}]:", ei.value.problems[0].message)


def test_a23_id_is_content_derived(tmp_path):
    from pmodel_core import decisions as D

    a, b = _row(), _row()
    assert a["id"] == b["id"] and D._ID.match(a["id"])
    assert _row(evidence="다른 근거")["id"] != a["id"]
    d = D.record(
        tmp_path,
        kind="reject",
        decision="거부",
        evidence="e",
        approved_by="t",
        refs={"content_id": "merkle:sha256:" + "b" * 64},
    )
    assert D.derive_id({k: v for k, v in d.as_dict().items() if k != "id"}) == d.id
    assert [x.id for x in D.load(tmp_path)] == [d.id]


def test_a23_negative_skipping_loader_would_pass(tmp_path):
    """깨진 줄을 건너뛰는 대역은 장부를 「읽어 버린다」 — 위 시험이 그 동작을 잡는다는 증거."""
    _write_ledger(tmp_path, [_row(), "{깨진 줄", {**_row(evidence="x"), "comment": 1}])
    got = _skipping_loader(tmp_path)
    print("음성 대조 A23(건너뛰는 대역):", len(got), "줄을 조용히 읽음")
    assert len(got) == 1  # 대역은 오류 없이 1 줄 — 실제 load 는 DecisionError(위 시험)


# ── A20 tokenizer_line 한글 probe ───────────────────────────────────────────


def _is_hangul(c: str) -> bool:
    return 0xAC00 <= ord(c) <= 0xD7A3


def _enc_a(s: str) -> list[int]:
    return [ord(c) for c in s]


def _enc_b(s: str) -> list[int]:
    """ASCII 는 A 와 같고 한글 음절만 둘로 자른다."""
    out = []
    for c in s:
        out += [ord(c) // 2, ord(c) % 2] if _is_hangul(c) else [ord(c)]
    return out


TOK_JSON = {
    "model": {"type": "BPE"},
    "normalizer": None,
    "added_tokens": [{"id": 1, "content": "<s>", "special": True}],
}


def _lines_differ(lines_mod) -> bool:
    a = lines_mod.tokenizer_line(
        tokenizer_json=TOK_JSON, special_token_ids={"bos": 1, "eos": 2}, encode=_enc_a
    )
    b = lines_mod.tokenizer_line(
        tokenizer_json=TOK_JSON, special_token_ids={"bos": 1, "eos": 2}, encode=_enc_b
    )
    return a != b


def test_a20_probe_categories_cover_four_scripts():
    from pmodel_core import lines as L

    text = "".join(L.PROBES)
    assert set(L.PROBES) == set(L.PROBE_CATEGORIES.values())
    have = {
        "hangul": any(_is_hangul(c) for c in text),
        "hanja": any(0x4E00 <= ord(c) <= 0x9FFF for c in text),
        "fullwidth_punct": any(
            0x3000 <= ord(c) <= 0x303F or 0xFF01 <= ord(c) <= 0xFF0F for c in text
        ),
        "emoji_astral": any(ord(c) > 0xFFFF for c in text),
    }
    assert all(have.values()), have


def test_a20_hangul_only_difference_changes_line():
    from pmodel_core import lines as L

    assert _enc_a("ABC xyz 123") == _enc_b("ABC xyz 123")  # (준비) ASCII 는 같다
    assert _lines_differ(L)
    same1 = L.tokenizer_line(
        tokenizer_json=TOK_JSON, special_token_ids={"bos": 1, "eos": 2}, encode=_enc_a
    )
    same2 = L.tokenizer_line(
        tokenizer_json=TOK_JSON, special_token_ids={"eos": 2, "bos": 1}, encode=_enc_a
    )
    assert same1 == same2, "special_token_ids 순서만 다른데 줄기가 갈림"


def test_a20_negative_probes_without_hangul(monkeypatch):
    from pmodel_core import lines as L

    stripped = {
        k: "".join(c for c in v if not _is_hangul(c)) for k, v in L.PROBE_CATEGORIES.items()
    }
    monkeypatch.setattr(L, "PROBE_CATEGORIES", stripped)
    print("음성 대조 A20(한글 뺀 probe): 두 줄기 다름 =", _lines_differ(L))
    assert not _lines_differ(L)


# ── A19 offset 코드포인트 ──────────────────────────────────────────────────


def _stub_checks():
    if str(STUB_A_SRC) not in sys.path:
        sys.path.insert(0, str(STUB_A_SRC))
    from pmodel_stub_a import checks

    return checks


SAMPLES = [
    "가나다 첫째 줄",
    "漢字 섞인 둘째",
    "이모지😀 넷째",
    "🎉👩‍💻 앞에 이모지",
    "전각，구두점。셋째",
]


def _cp_record(i: int, text: str, word: str) -> dict:
    a = text.index(word)
    return {
        "id": f"r-{i:03d}",
        "text": text,
        "spans": [{"start": a, "end": a + len(word), "text": word}],
    }


def _byte_record(i: int, text: str, word: str) -> dict:
    a = len(text[: text.index(word)].encode("utf-8"))
    return {
        "id": f"r-{i:03d}",
        "text": text,
        "spans": [{"start": a, "end": a + len(word.encode("utf-8")), "text": word}],
    }


def _utf16_record(i: int, text: str, word: str) -> dict:
    a = len(text[: text.index(word)].encode("utf-16-le")) // 2
    return {
        "id": f"r-{i:03d}",
        "text": text,
        "spans": [{"start": a, "end": a + len(word.encode("utf-16-le")) // 2, "text": word}],
    }


WORDS = ["줄", "둘째", "넷째", "앞에", "셋째"]  # 각 문장에서 앞에 비 ASCII 가 있는 말


def test_a19_codepoint_spans_pass():
    chk = _stub_checks()
    recs = [_cp_record(i, t, w) for i, (t, w) in enumerate(zip(SAMPLES, WORDS, strict=True))]
    assert all(unicodedata.is_normalized("NFC", r["text"]) for r in recs)
    assert chk.spans_problems(recs) == []
    assert chk.order_problems(recs) == [] and chk.nfc_problems(recs) == []


@pytest.mark.parametrize("unit", ["utf8_bytes", "utf16_units"])
def test_a19_negative_other_units_rejected(unit):
    chk = _stub_checks()
    make = _byte_record if unit == "utf8_bytes" else _utf16_record
    recs = [make(i, t, w) for i, (t, w) in enumerate(zip(SAMPLES, WORDS, strict=True))]
    probs = chk.spans_problems(recs)
    print(f"음성 대조 A19[{unit}]: 거부 {len(probs)}/{len(recs)}", probs[:1])
    # UTF-16: BMP 만 있는 문장은 코드포인트와 같다 — 아스트랄 이모지가 span 앞에 있는 문장(이모지·🎉)만 갈린다
    want = len(recs) if unit == "utf8_bytes" else 2
    assert len(probs) == want


# ── A18 권리 meet 단위 2건(계획 P0 「그 뒤」) ──────────────────────────────────


def test_a18_control_parent_not_in_meet_train_not_deny():
    """학습 산출물: 데이터 parent(train allow, carries_rights) + 제어 parent(id_registry, 권리 없음 = 전부 deny)."""
    from pmodel_core import rights as Rt

    data = {"train": "allow", "store": "allow"}
    control = {}  # 제어 parent 의 권리(빈 = 전부 deny)
    child = {"train": "allow", "store": "allow"}
    carrying = [data]  # 제어 parent 는 호출자가 넣지 않음(carries_rights = false)
    assert Rt.meet(carrying)["train"] == "allow"
    assert Rt.ceiling_problems(child, carrying) == []
    # 음성 대조: 제어 parent 까지 meet 에 넣는 대역 → train deny 가 나와 잡힘
    wrong = Rt.meet([data, control])
    print(
        "음성 대조 A18(제어 parent 를 meet 에):",
        wrong["train"],
        Rt.ceiling_problems(child, [data, control])[:1],
    )
    assert wrong["train"] == "deny" and Rt.ceiling_problems(child, [data, control])


def test_a18_poc_only_upstream_serve_output_allowed_as_poc_only():
    from pmodel_core import rights as Rt

    up = {"serve_output": "poc_only", "evaluate": "allow"}
    assert Rt.ceiling_problems({"serve_output": "poc_only"}, [up]) == []
    assert Rt.ceiling_problems({"serve_output": "allow"}, [up]) != []  # 상승은 잡힘
    assert Rt.meet([up])["serve_output"] == "poc_only"


# ── A14 frozen(단위) ───────────────────────────────────────────────────────


def _gates_env(
    tmp_path: Path,
    *,
    threshold: float = 0.5,
    frozen_ver: str | None = None,
    decision: str | None = None,
):
    from pmodel_core import gates as G
    from pmodel_core import spec as S

    tool = tmp_path / "tool.toml"
    tool.write_text(
        '[tool]\nname = "t"\n[[produces]]\ntype = "smoke_results"\nrole = "out"\n'
        '[measures]\nnames = ["t.acc"]\n',
        encoding="utf-8",
    )
    decl = S.load_tool(tool)
    cfg = {"th": {"acc": threshold}}
    recipe = {"stages": {"ev": {"tool": "t", "command": "x"}}}
    g = {
        "stage": "ev",
        "role": "out",
        "measure": "t.acc",
        "op": ">=",
        "threshold_ref": "th.acc",
        "blocking": True,
        "status": "active",
        "frozen": True,
        "frozen_version": frozen_ver or "sha256:" + "0" * 64,
        "frozen_decision": decision or "R-00000000",
    }
    p = tmp_path / "gates.toml"

    def write(spec, config=None):
        lines = ["schema_version = 1", '[gates."ev.acc"]']
        lines += [f"{k} = {json.dumps(v)}" for k, v in spec.items()]
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return G.load_gates(p, config=config or cfg, recipe=recipe, tools={"t": decl})

    return G, write, g, cfg


def test_a14_frozen_change_refuses_and_decision_reopens(tmp_path):
    from pmodel_core import decisions as D

    G, write, g, cfg = _gates_env(tmp_path)
    ver = G.preregistration_version(write(g).gates["ev.acc"], cfg)
    d = D.record(
        tmp_path,
        kind="gate_change",
        decision="사전 등록",
        evidence="e",
        approved_by="t",
        refs={"gate_id": "ev.acc", "gate_version": ver},
    )
    gs = write({**g, "frozen_version": ver, "frozen_decision": d.id})
    gate = gs.gates["ev.acc"]
    assert G.frozen_problems(gs, config=cfg, decisions=D.load(tmp_path)) == []
    assert G.evaluate(gate, {"t.acc": 0.9}, config=cfg).outcome == G.PASS
    cfg2 = {"th": {"acc": 0.6}}  # config 기준값을 바꿈
    with pytest.raises(G.GateFrozenChanged) as ei:
        G.evaluate(gate, {"t.acc": 0.9}, config=cfg2)
    assert ei.value.code == "gate_frozen_changed"
    assert [p.code for p in G.frozen_problems(gs, config=cfg2, decisions=D.load(tmp_path))] == [
        "gate_frozen_changed"
    ]
    # gate_change 결정 + frozen_version 갱신 뒤 통과
    ver2 = G.preregistration_version(gate, cfg2)
    d2 = D.record(
        tmp_path,
        kind="gate_change",
        decision="기준 변경",
        evidence="e",
        approved_by="t",
        refs={"gate_id": "ev.acc", "gate_version": ver2},
    )
    gs2 = write({**g, "frozen_version": ver2, "frozen_decision": d2.id})
    assert G.frozen_problems(gs2, config=cfg2, decisions=D.load(tmp_path)) == []
    assert G.evaluate(gs2.gates["ev.acc"], {"t.acc": 0.9}, config=cfg2).outcome == G.PASS


def test_a14_negative_missing_decision_and_ignoring_frozen(tmp_path):
    from pmodel_core import decisions as D

    G, write, g, cfg = _gates_env(tmp_path)
    ver = G.preregistration_version(write(g).gates["ev.acc"], cfg)
    gs = write({**g, "frozen_version": ver, "frozen_decision": "R-12345678"})  # 없는 결정 id
    probs = G.frozen_problems(gs, config=cfg, decisions=D.load(tmp_path))
    assert [p.code for p in probs] == ["gate_frozen_changed"]
    assert [p.code for p in G.frozen_problems(gs, config=cfg, decisions=None)] == [
        "gate_frozen_changed"
    ]  # 못 읽음 ≠ 있음
    # frozen 을 무시하는 대역(frozen 플래그를 끈 같은 게이트)은 바뀐 기준으로 판정을 낸다 — 위 시험이 잡는 것
    import dataclasses

    ignoring = dataclasses.replace(gs.gates["ev.acc"], frozen=False)
    r = G.evaluate(ignoring, {"t.acc": 0.9}, config={"th": {"acc": 0.6}})
    print("음성 대조 A14(frozen 무시 대역): 판정 =", r.outcome)
    assert r.outcome == G.PASS


# ── A05 쓰기 규약 — 노출 창 없음(SIGKILL 감시) ───────────────────────────────

_WRITER = r"""
import json, os, sys, time
from pathlib import Path
from pmodel_core import keyindex, manifest as M, partial as P
out = Path(sys.argv[1]); mode = sys.argv[2]; start = int(sys.argv[3]); count = int(sys.argv[4]) if len(sys.argv) > 4 else 100000
def body(i):
    return {"tool": "w", "tool_version": "0.1.0", "role": "r", "command": "c", "contract_version": 1,
            "params": {"i": i}, "params_hash_excludes": [], "parents_in_run": {}}
for i in range(start, start + count):
    b = body(i)
    key = M.derivation_key(parents=[], params_hash=M.params_hash(b["params"]), resolved_config_sha256=M.resolved_config_sha256(body=b),
        tool="w", tool_version="0.1.0", engine=None, engine_versions=None, contract_version=1, source_digest=None,
        image_digest=None, tokenizer_line=None, chat_line=None, seed=None)
    part = P.Partial(out, key, "s")
    for c in range(3):
        name = f"c{c}.bin"; data = os.urandom(20000)
        if mode == "broken_receipt_first":
            (part.dir / f"{name}.receipt.json").write_text(json.dumps({"status": "completed", "sig": "s",
                "claim_owner": os.getpid(), "started_at": None, "finished_at": None, "files": [name]}))
            time.sleep(0.002)
            (part.dir / name).write_bytes(data)
        else:
            part.claim(name, "s"); part.write_file(name, data); part.complete(name, "s", {}, [name])
    if mode == "broken_dir_first":
        final = out / "w" / "n" / f"{i:012x}"
        final.mkdir(parents=True)
        (final / "data.bin").write_bytes(os.urandom(50000)); time.sleep(0.002)
        (final / "manifest.json").write_text("{}")
        continue
    w = M.ArtifactWriter(out, tool="w", name="n")
    for k in range(4):
        (w.path / f"f{k}.bin").write_bytes(os.urandom(50000))
    M.write_resolved_config(w.path, body=b)
    d = w.commit({"contract_version": 1, "resumed_from": None, "derivation_key": key, "name": "n", "type": "t",
        "provenance_class": "derived", "parents": [], "producer": {"tool": "w", "tool_version": "0.1.0", "engine": None,
        "engine_versions": None, "image_digest": None, "git_sha": None}, "params_hash": M.params_hash(b["params"]),
        "resolved_config": M.RESOLVED_CONFIG_NAME, "tokenizer_line": None, "chat_line": None, "rights": {}, "measures": None})
    keyindex.record(out, key, d)
"""


def exposure_scan(out: Path) -> list[str]:
    """한 번 훑기: manifest 없는 최종 디렉터리·내용 없는(깨진) 포인터·files 가 빠진 completed receipt."""
    bad = []
    nd = out / "w" / "n"
    if nd.is_dir():
        for e in os.scandir(nd):
            if (
                e.is_dir()
                and not e.name.startswith("_")
                and not os.path.isfile(os.path.join(e.path, "manifest.json"))
            ):
                bad.append(f"manifest 없는 최종 디렉터리 {e.name}")
    bk = out / "_index" / "by-key"
    if bk.is_dir():
        for e in os.scandir(bk):
            if e.name.endswith(".tmp"):
                continue
            try:
                doc = json.loads(Path(e.path).read_text(encoding="utf-8"))
                if not (out / doc["path"] / "manifest.json").is_file():
                    bad.append(f"포인터가 가리키는 manifest 없음 {e.name}")
            except (OSError, ValueError, KeyError) as x:
                if Path(e.path).exists():
                    bad.append(f"내용 없는 포인터 {e.name}: {x}")
    pr = out / "_partial"
    if pr.is_dir():
        for r in pr.glob("*/*/*.receipt.json"):
            try:
                doc = json.loads(r.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue  # receipt 자체는 os.replace — 읽는 순간 사라질 수 있을 뿐 반쯤 쓴 것은 보이지 않음
            if doc.get("status") == "completed" and not all(
                (r.parent / f).is_file() for f in doc.get("files") or []
            ):
                bad.append(f"files 가 빠진 completed receipt {r.name}")
    return bad


def watch_and_kill(tmp_path: Path, mode: str, *, kills: int, seed: int) -> list[str]:
    out = tmp_path / f"out_{mode}"
    out.mkdir()
    script = tmp_path / "writer.py"
    script.write_text(_WRITER, encoding="utf-8")
    seen: list[str] = []
    stop = threading.Event()

    def watcher():
        while not stop.is_set():
            seen.extend(exposure_scan(out))

    th = threading.Thread(target=watcher, daemon=True)
    th.start()
    rnd = random.Random(seed)
    try:
        for k in range(kills):
            pr = subprocess.Popen(
                [sys.executable, str(script), str(out), mode, str(k * 1000)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )
            time.sleep(rnd.uniform(0.15, 0.5))
            pr.send_signal(signal.SIGKILL)
            pr.wait(timeout=10)
            err = pr.stderr.read().decode("utf-8", "replace") if pr.stderr else ""
            if (
                "Traceback" in err
            ):  # (준비) 쓰는 프로세스가 스스로 죽으면 시험이 쓰기를 보지 못함 — 통과·실패 어느 쪽도 뜻 없음
                raise AssertionError(f"쓰는 프로세스가 예외로 끝남({mode}):\n{err[-1500:]}")
            if seen and mode != "ok":
                break
    finally:
        stop.set()
        th.join(timeout=10)
    seen.extend(exposure_scan(out))
    return seen


def test_a05_no_exposure_window_under_sigkill(tmp_path):
    seen = watch_and_kill(tmp_path, "ok", kills=6, seed=5)
    out = tmp_path / "out_ok"
    n_final = len(list((out / "w" / "n").glob("*/manifest.json")))
    assert n_final > 0, (
        "(준비) 감시하는 동안 완성 산출물이 하나도 생기지 않음 — 시험이 쓰기를 보지 못함"
    )
    assert seen == [], seen[:5]
    print(
        f"A05: 완성 {n_final}개, 남은 _tmp-* {len(list(out.glob('_tmp-*')))}개(보이지 않음), 노출 0"
    )


def stepwise_scan(tmp_path: Path, mode: str, monkeypatch, count: int = 3) -> tuple[list[str], int]:
    """결정적 관찰: 쓰기 함수를 이 프로세스에서 돌리며 파일 시스템 동작(rename·replace·mkdir·fsync·write) **하나마다** 노출을
    훑는다 — 타이밍에 기대지 않는다(감시 스레드는 짧은 창을 놓칠 수 있음). → (노출 목록, 훑은 횟수)."""
    import builtins

    out = tmp_path / f"step_{mode}"
    out.mkdir()
    seen: list[str] = []
    n = [0]
    busy = [False]

    def after(fn):
        def w(*a, **k):
            r = fn(*a, **k)
            if not busy[0]:
                busy[0] = True
                try:
                    n[0] += 1
                    seen.extend(exposure_scan(out))
                finally:
                    busy[0] = False
            return r

        return w

    for name in ("replace", "rename", "mkdir", "fsync"):
        monkeypatch.setattr(os, name, after(getattr(os, name)))
    for name in ("write_text", "write_bytes", "mkdir"):
        monkeypatch.setattr(Path, name, after(getattr(Path, name)))
    monkeypatch.setattr(time, "sleep", lambda s: None)
    monkeypatch.setattr(sys, "argv", ["writer", str(out), mode, "0", str(count)])
    code = compile(_WRITER, "writer.py", "exec")
    exec(code, {"__name__": "__writer__", "__builtins__": builtins})
    return seen, n[0]


def test_a05_every_step_has_no_exposure(tmp_path, monkeypatch):
    seen, steps = stepwise_scan(tmp_path, "ok", monkeypatch)
    assert steps > 30, f"(준비) 훑은 동작이 {steps} 개뿐 — 훅이 쓰기 함수에 걸리지 않음"
    assert len(list((tmp_path / "step_ok/w/n").glob("*/manifest.json"))) == 3
    assert seen == [], seen[:5]
    print(f"A05 단계별: 동작 {steps} 개마다 훑음, 노출 0")


@pytest.mark.parametrize("mode", ["broken_receipt_first", "broken_dir_first"])
def test_a05_negative_broken_writer_is_caught(tmp_path, monkeypatch, mode):
    seen, steps = stepwise_scan(tmp_path, mode, monkeypatch)
    print(f"음성 대조 A05[{mode}]: 동작 {steps} 개 중 노출 {len(seen)}건, 예 {seen[:1]}")
    assert seen


# ── A11 ⑤ 단위: 토큰은 문항 산출물마다 한 번만 소비(O_EXCL) ─────────────────────


def _used_files(d: Path, h: str) -> set[str]:
    return {p.name for p in d.glob(f"{h}*.used")}


def test_a11_access_verify_consumes_once_per_suite(tmp_path):
    """토큰 하나로 봉인 문항 산출물 둘을 연다 — 산출물마다 `<hash>.<id12>.used` 를 O_EXCL 로 한 번씩(spine.md §5.7 15:30 판)."""
    from pmodel_core import access as A

    token = "ab" * 32
    h = A.token_hash(token)
    d = tmp_path / A.TOKENS_DIR
    d.mkdir(parents=True)
    c1, c2 = "merkle:sha256:" + "c" * 64, "merkle:sha256:" + "d" * 64
    (d / f"{h}.json").write_text(
        json.dumps({"tier": "gate_once", "suite_content_ids": [c1, c2]}), encoding="utf-8"
    )
    A.verify(tmp_path, token, tier="gate_once", suite_content_id=c1)
    A.verify(tmp_path, token, tier="gate_once", suite_content_id=c2)  # 같은 토큰, 다른 문항 = 허용
    assert _used_files(d, h) == {f"{h}.{'c' * 12}.used", f"{h}.{'d' * 12}.used"}
    for c in (c1, c2):
        with pytest.raises(A.AccessDenied):
            A.verify(
                tmp_path, token, tier="gate_once", suite_content_id=c
            )  # 문항마다 두 번째 = 거부
    with pytest.raises(A.AccessDenied):
        A.verify(
            tmp_path, token, tier="gate_once", suite_content_id="merkle:sha256:" + "e" * 64
        )  # 토큰이 열지 않는 문항
    with pytest.raises(A.AccessDenied):
        A.verify(tmp_path, None, tier="gate_once", suite_content_id=c1)  # 토큰 없음
    with pytest.raises(A.AccessDenied):
        A.verify(
            tmp_path, "cd" * 32, tier="gate_once", suite_content_id=c1
        )  # spine 이 내지 않은 토큰


# ── A14 gate_version 칸(spine.md §5.6, 15:00 판): 판정·승격에 닿는 칸만 ─────────────


def test_a14_gate_version_ignores_wording_status_and_ref_names(tmp_path):
    G, write, g, cfg = _gates_env(tmp_path)
    base = {k: v for k, v in g.items() if k not in ("frozen", "frozen_version", "frozen_decision")}
    v0 = G.current_version(write(base).gates["ev.acc"], cfg)
    cfg2 = {"th": {"acc": 0.5, "acc2": 0.5}}
    pend = G.current_version(write({**base, "status": "pending_tool"}).gates["ev.acc"], cfg)
    assert pend == v0, (
        "pending_tool → active 전환이 gate_version 을 바꿈(frozen 게이트가 판정 불가가 됨)"
    )
    for label, spec in {
        "근거 문구": {**base, "basis": "다른 근거"},
        "요약 문구": {**base, "summary": "다른 요약"},
        "참조 키 이름(값 같음)": {**base, "threshold_ref": "th.acc2"},
    }.items():
        assert G.current_version(write(spec, cfg2).gates["ev.acc"], cfg2) == v0, label
    for label, spec, c in (
        ("기준값", base, {"th": {"acc": 0.6}}),
        ("연산자", {**base, "op": ">"}, cfg),
        ("blocking", {**base, "blocking": False}, cfg),
    ):
        assert G.current_version(write(spec, c).gates["ev.acc"], c) != v0, label


# ── R7 외삽 배수는 인자(config compute.extrapolation_alert_factor 한 곳, X2) ───────────


def test_r7_extrapolation_factor_is_the_argument():
    from pmodel_core import config as C

    sm = {"demo.extrapolated_full": {"wall_seconds": 100.0, "peak_rss_mb": 50}}
    full = {"demo.wall_seconds": 201.0, "demo.peak_rss_mb": 50}
    assert C.extrapolation_alerts("demo", sm, full, factor=2.0)  # 2배 넘음
    assert (
        C.extrapolation_alerts("demo", sm, full, factor=3.0) == []
    )  # 같은 값, 배수만 3 → 알림 없음(상수 아님)
    assert C.extrapolation_alerts("demo", sm, {**full, "demo.wall_seconds": 301.0}, factor=3.0)
    for bad in (0, -1, None):
        out = C.extrapolation_alerts("demo", sm, full, factor=bad)
        assert out and all(x.startswith("대조하지 못함") for x in out), (bad, out)
    assert not hasattr(C, "EXTRAPOLATION_FACTOR"), (
        "설정값이 코드 상수로 남음(D2-0049 — 집은 config 한 곳)"
    )
