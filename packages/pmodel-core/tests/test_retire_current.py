# SPDX-License-Identifier: Apache-2.0
"""은퇴 점검 화면(ux m3, D2-0071 ⑤, ux 재점검 2026-10-16) — 지금 쓰는 산출물은 끝 코드 4, `_retired/` 경로는 3.

설계 정본: docs/design/architecture.md §7(밑줄 디렉터리 `_retired/`), docs/tools/spine.md 「은퇴 점검」.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from pmodel_core import manifest as M
from pmodel_core import retire as R


def _commit(out: Path, tool: str, name: str, text: str, parents: list[dict] | None = None) -> Path:
    w = M.ArtifactWriter(out, tool=tool, name=name)
    (w.path / "data.txt").write_text(text, encoding="utf-8")
    body = {
        "tool": tool,
        "tool_version": "0.1.0",
        "role": "out",
        "command": "build",
        "contract_version": 1,
        "parents_in_run": {p["role"]: p["content_id"] for p in parents or []},
        "params": {},
        "params_hash_excludes": [],
    }
    M.write_resolved_config(w.path, body=body)
    return w.commit(
        {
            "contract_version": 1,
            "resumed_from": None,
            "derivation_key": "sha256:" + "0" * 64,
            "name": name,
            "type": "t",
            "provenance_class": "derived",
            "parents": parents or [],
            "producer": {
                "tool": tool,
                "tool_version": "0.1.0",
                "engine": None,
                "engine_versions": None,
                "image_digest": None,
                "git_sha": None,
            },
            "params_hash": M.params_hash({}),
            "resolved_config": M.RESOLVED_CONFIG_NAME,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": {},
            "measures": None,
        }
    )


def _cid(d: Path) -> str:
    return M.read_manifest(d)["content_id"]


def _status(out: Path, stage: str, key: str, doc: dict | str) -> Path:
    p = out / "_runs" / stage / key / "status.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(doc if isinstance(doc, str) else json.dumps(doc), encoding="utf-8")
    return p


def test_in_use_target_stops_with_4_and_no_move_line(tmp_path, capsys):
    """음성 대조: 대상이 status.json 이 가리키는 지금 쓰는 산출물이면 끝 코드 4, 옮기기 명령 줄을 내지 않는다.

    자식(b)이 있어도 4 가 먼저다 — 자식부터 은퇴하라고 하면 지금 쓰는 계보를 통째로 옮기게 된다.
    """
    out = tmp_path / "output"
    a = _commit(out, "ing", "s1-raw", "a\n")
    b = _commit(out, "ing", "s1-text", "b\n", [{"role": "raw", "content_id": _cid(a)}])
    # 다른 기계의 절대경로로 적혀 있어도 끝 세 조각(<도구>/<이름>/<id>)으로 맞춘다
    _status(
        out,
        "build",
        "s1",
        {
            "state": "completed",
            "raw": f"/elsewhere/output/ing/s1-raw/{a.name}",
            "text": str(b),
            "cached": {"raw": True},
        },
    )
    r = R.retire_check(out, _cid(a))
    assert r.current == {a: ["_runs/build/s1/status.json"], b: ["_runs/build/s1/status.json"]}
    assert r.target_in_use
    assert R.main([str(a)]) == 4
    text = capsys.readouterr().out
    assert (
        "  지금 쓰는 산출물이다 — _runs/build/s1/status.json 이 가리킴(마지막 실행이 쓰거나 재사용). 옮기지 않는다."
        in text
    ), text
    assert "주의:" not in text, text  # 맺음 줄이 이미 말한다 — 같은 말을 두 번 하지 않는다
    assert f"자식: {b}  (role raw) (지금 쓰는 산출물 — status.json 이 가리킴)" in text, text
    assert "mv " not in text and "mkdir" not in text, text
    assert "현재 판" not in text, text
    # --allow-current 여도 자식이 있으면 막힘(1)
    assert R.main([str(a), "--allow-current"]) == 1
    # 잎(b)은 --allow-current 로만 통과(0) + 경고 + 옮기기 명령
    assert R.main([str(b)]) == 4
    assert "mv " not in capsys.readouterr().out
    assert R.main([str(b), "--allow-current"]) == 0
    text = capsys.readouterr().out
    assert "경고: 지금 쓰는 산출물을 --allow-current 로 통과시킨다" in text, text
    assert (
        "주의: 지금 쓰는 산출물이다 — _runs/build/s1/status.json 이 가리킴(마지막 실행이 쓰거나 재사용)"
        in text
    ), text
    assert f"mv {b} {out / '_retired' / 'ing' / 's1-text'}/" in text, text


def test_not_current_has_no_marker(tmp_path, capsys):
    out = tmp_path / "output"
    a = _commit(out, "ing", "s1-raw", "a\n")
    old = _commit(out, "ing", "s1-raw", "old\n")
    _status(out, "build", "s1", {"raw": str(a)})
    assert R.main([str(old)]) == 0
    text = capsys.readouterr().out
    assert "지금 쓰는" not in text and "경고" not in text, text


def test_retired_place_path_is_3_with_restore_line(tmp_path, capsys):
    """음성 대조: `_retired/<도구>/<이름>/<id>` 경로를 주면 끝 코드 3 + 되살리는 명령.

    고치기 전에는 세 단계 위(`_retired`)를 output 루트로 잡아 `_retired/_retired/…` 로 옮기는 명령을 냈다.
    """
    out = tmp_path / "output"
    a = _commit(out, "ing", "s1-raw", "a\n")
    home = out / "_retired" / "ing" / "s1-raw"
    home.mkdir(parents=True)
    shutil.move(str(a), str(home))
    gone = home / a.name
    assert R.main([str(gone)]) == 3
    text = capsys.readouterr().out
    assert (
        f"이미 은퇴한 자리다({gone}) — 옮길 것이 없다. 되살리려면 `mv {gone} {out / 'ing' / 's1-raw'}/`"
        in text
    ), text
    assert "_retired/_retired" not in text, text
    assert R.main([str(gone), "--output", str(out)]) == 3


def test_help_epilog_lists_exit_codes(capsys):
    with pytest.raises(SystemExit):
        R.main(["--help"])
    text = capsys.readouterr().out
    for code, _ in R.EXIT_CODES:
        assert f"\n  {code}  " in text, text
    assert "--allow-current" in text and "지금 쓰는 산출물" in text, text


def test_pass_says_move_to_retired_then_already_retired(tmp_path, capsys):
    out = tmp_path / "output"
    a = _commit(out, "ing", "s1-raw", "a\n")
    cid = _cid(a)
    assert R.main([str(a)]) == 0
    text = capsys.readouterr().out
    home = out / "_retired" / "ing" / "s1-raw"
    assert f"mkdir -p {home} && mv {a} {home}/" in text, text
    assert "지우" not in text, text  # 은퇴 = 옮기기(D2-0071 ⑤), 최종 삭제만 사람
    home.mkdir(parents=True)
    shutil.move(str(a), str(home))
    # 옮긴 뒤: `_retired/` 는 밑줄 디렉터리라 훑기에서 빠지고, 장부로 「이미 은퇴됨」 + 옮겨 둔 자리
    assert R.main([cid, "--output", str(out)]) == 3
    text = capsys.readouterr().out
    assert f"옮겨 둔 자리 {home / a.name}" in text, text


def test_unreadable_status_is_noted_not_blocking(tmp_path, capsys):
    out = tmp_path / "output"
    a = _commit(out, "ing", "s1-raw", "a\n")
    st = _status(out, "build", "s1", "{broken")
    assert R.main([str(a)]) == 0
    assert (
        f"참고: status.json 을 읽지 못해 지금 쓰는 산출물인지 모른다: {st}"
        in capsys.readouterr().out
    )
