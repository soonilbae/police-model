# SPDX-License-Identifier: Apache-2.0
"""규칙 판 5(ingest 회차 2, 감사 M1·L2·L3) — 재실행 머리 `pmodel tool`·paths origin 꼴·은퇴 점검.

설계 정본: docs/design/architecture.md §5.3(`pmodel tool <도구> <명령> -c <cfg>`)·§6.3 「판 번호와 은퇴」·§6.6.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from pmodel_core import config as C
from pmodel_core import manifest as M
from pmodel_core import retire as R

H = "0" * 64


def _body(**over) -> dict:
    b = {
        "tool": "demo",
        "tool_version": "0.1.0",
        "role": "out",
        "command": "build",
        "contract_version": 1,
        "parents_in_run": {},
        "params": {"x": 1},
        "params_hash_excludes": [],
    }
    b.update(over)
    return b


def _head(rerun: str, tool: str = '["demo", "0.1.0"]', rules: int | None = None) -> str:
    rv = M.MANIFEST_RULES_VERSION if rules is None else rules
    return f"# pmodel resolved_config (manifest rules {rv})\n{rerun}\n# tool: {tool}\n"


def _ctx(root: Path, paths: dict) -> Path:
    return M.write_run_context(
        root,
        argv=["x"],
        recipe=None,
        origin={},
        paths=paths,
        re_run="python -m pmodel_demo build --params resolved_config.yaml",
    )


# ── 재실행 머리 (§5.3·§6.6) ──────────────────────────────────────────────


def test_rules_version_is_7():
    """판 5 의 규칙(재실행 머리·origin 꼴·은퇴 점검)은 판 6(D2-0070, parents_in_run)·판 7(행위 10개 등)에서도 그대로다."""
    assert M.MANIFEST_RULES_VERSION == 7


def test_rerun_header_is_pmodel_tool_form(tmp_path):
    p = M.write_resolved_config(tmp_path, body=_body())
    rows = p.read_text(encoding="utf-8").split("\n")
    assert rows[1] == "# re-run: pmodel tool demo build -c resolved_config.yaml"
    got = M.read_resolved_config(p)
    assert got["tool"] == ["demo", "0.1.0"] and got["command"] == "build" and got["body"] == _body()


def test_header_is_function_of_body_only():
    """머리는 규칙 판·본문의 함수 — 단계 이름 같은 바깥 인자를 받지 않는다(같은 본문 = 같은 바이트)."""
    a = M.render_resolved_config(body=_body())
    assert a == M.render_resolved_config(body=json.loads(json.dumps(_body())))
    assert M.resolved_config_sha256(body=_body()) != M.resolved_config_sha256(
        body=_body(command="other")
    )
    with pytest.raises(TypeError):
        M.render_resolved_config(stage="register", body=_body())  # type: ignore[call-arg]


@pytest.mark.parametrize(
    "rerun",
    [
        "# re-run: pmodel tool demo build -c resolved_config.yaml --corpus /DATA/x",  # argv 섞기
        "# re-run: pmodel tool demo build -c resolved_config.yaml corpus_dir=/x",  # dotlist 섞기
        "# re-run: pmodel run register --recipe resolved_config.yaml",  # 판 4 꼴
        "# re-run: pmodel tool demo other -c resolved_config.yaml",  # 본문 command 와 다름
        "# re-run: pmodel tool other build -c resolved_config.yaml",  # 본문 tool 과 다름
    ],
)
def test_header_with_foreign_rerun_rejected(tmp_path, rerun):
    """음성 대조: 재실행 줄에 argv·dotlist 를 섞거나 본문과 다른 값을 쓰면 읽기에서 멈춘다."""
    p = tmp_path / M.RESOLVED_CONFIG_NAME
    p.write_text(
        _head(rerun) + json.dumps(_body(), indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(M.ManifestError, match="머리|바이트"):
        M.read_resolved_config(p)


@pytest.mark.parametrize(
    "over",
    [
        {"command": "build --corpus /DATA/x"},
        {"command": "build\n# argv: x"},
        {"command": "Build"},
        {"tool": "demo x"},
        {"tool": "demo_x"},
    ],
)
def test_body_tool_command_grammar(tmp_path, over):
    """본문 tool·command 는 머리 한 줄에 들어가므로 공백·줄바꿈 없는 이름이어야 한다(argv 를 숨겨 넣을 수 없게)."""
    with pytest.raises(M.ManifestError, match="tool|command"):
        M.write_resolved_config(tmp_path, body=_body(**over))


def test_rules4_artifact_judged_old(tmp_path):
    p = tmp_path / M.RESOLVED_CONFIG_NAME
    p.write_text(
        _head("# re-run: pmodel run register --recipe resolved_config.yaml", rules=4)
        + json.dumps(_body(), indent=2, sort_keys=True)
        + "\n",
        encoding="utf-8",
    )
    assert M.artifact_rules_version(tmp_path) == 4
    with pytest.raises(M.ManifestError, match="규칙 판 4 로 만든"):
        M.read_resolved_config(p)


@pytest.mark.parametrize(
    "first, want",
    [
        ("# pmodel resolved_config (manifest rules 3)\n", "규칙 판 3 으로 만든"),
        ("# pmodel resolved_config (manifest rules 6)\n", "규칙 판 6 으로 만든"),
        ("# pmodel resolved_config (manifest rules 8)\n", "규칙 판 8 로 만든"),
        ("", "규칙 판 3 이전 으로 만든"),
    ],
)
def test_old_rules_message_particle(tmp_path, first, want):
    """옛 판 거부 문구의 조사: 받침 있는 읽기(3 삼·6 육·이전)는 「으로」, 나머지(4 사·8 팔)는 「로」."""
    p = tmp_path / M.RESOLVED_CONFIG_NAME
    p.write_text(first + '# re-run: x\n# tool: ["demo", "0.1.0"]\n{}\n', encoding="utf-8")
    with pytest.raises(M.ManifestError, match=want):
        M.read_resolved_config(p)


# ── paths origin 꼴 (§6.6 run_context) ───────────────────────────────────


@pytest.mark.parametrize(
    "origin",
    [
        "인자",
        "env PMODEL_OUTPUT",
        "env",
        "pmodel.toml (/x/pmodel.toml)",
        "pmodel.toml",
        "기본값(pmodel.toml 옆 output/)",
        "기본값 (pmodel.toml 옆)",
    ],
)
def test_path_origin_good(tmp_path, origin):
    _ctx(tmp_path, {"output_dir": {"path": "/abs/out", "origin": origin}})


@pytest.mark.parametrize(
    "origin",
    [
        "",
        " 인자",
        "args",
        "환경변수 PMODEL_OUTPUT",
        "envPMODEL_OUTPUT",
        "pmodel.tomlx",
        "기본",
        "기본값:x",
        "인자\n",
        None,
        3,
    ],
)
def test_path_origin_bad(tmp_path, origin):
    """음성 대조: 닫힌 네 값으로 시작하지 않거나 뒤가 공백·`(` 가 아닌 origin 은 쓰기에서 멈춘다."""
    with pytest.raises(M.ManifestError, match="origin"):
        _ctx(tmp_path, {"output_dir": {"path": "/abs/out", "origin": origin}})
    assert not (tmp_path / "logs" / M.RUN_CONTEXT_NAME).exists()


def test_path_must_be_absolute(tmp_path):
    with pytest.raises(M.ManifestError, match="절대경로"):
        _ctx(tmp_path, {"output_dir": {"path": "output", "origin": "인자"}})


def test_settings_origins_always_valid(tmp_path):
    """config.describe 가 빈 origin 을 내지 않는다 — load_settings 의 세 갈래 모두 검사를 통과한다."""
    root = tmp_path / "repo"
    root.mkdir()
    (root / "pmodel.toml").write_text('corpus_dir = "c"\n', encoding="utf-8")
    s = C.load_settings(root, env={"PMODEL_OUTPUT": str(tmp_path / "o")})
    for row in C.describe(s):
        assert row["origin"], row
        M.check_path_origin(row["origin"])
    assert {r["key"]: r["origin"].split(" ")[0].split("(")[0] for r in C.describe(s)} == {
        "corpus_dir": "pmodel.toml",
        "output_dir": "env",
        "work_dir": "기본값",
    }


def test_settings_without_origins_rejected(tmp_path):
    """음성 대조: 출처 없이 만든 Settings 는 생성 시점에 멈춘다(예전에는 describe 가 빈 문자열을 냈다)."""
    with pytest.raises(C.ConfigError, match="origin|출처"):
        C.Settings(config_file=None, corpus_dir=tmp_path, output_dir=tmp_path, work_dir=tmp_path)


# ── 은퇴 점검 (§6.3 「판 번호와 은퇴」) ───────────────────────────────────


def _commit(out: Path, tool: str, name: str, text: str, parents: list[dict] | None = None) -> Path:
    w = M.ArtifactWriter(out, tool=tool, name=name)
    (w.path / "data.txt").write_text(text, encoding="utf-8")
    if parents:  # 판 6(D2-0070): parent 는 resolved_config 본문으로 정체성에 든다
        M.write_resolved_config(
            w.path,
            body=_body(
                tool=tool, params={}, parents_in_run={p["role"]: p["content_id"] for p in parents}
            ),
        )
    return w.commit(
        {
            "contract_version": 1,
            "resumed_from": None,
            "derivation_key": "sha256:" + H,
            "name": name,
            "type": "text_jsonl",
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
            "resolved_config": M.RESOLVED_CONFIG_NAME if parents else None,
            "tokenizer_line": None,
            "chat_line": None,
            "rights": {},
            "measures": None,
        }
    )


def _cid(d: Path) -> str:
    return M.read_manifest(d)["content_id"]


def test_retire_check_reports_children(tmp_path):
    """음성 대조: 은퇴 대상을 parents 로 가리키는 산출물이 있으면 보고하고 막는다(지우지 않음)."""
    out = tmp_path / "output"
    a = _commit(out, "ing", "a-raw", "a\n")
    b = _commit(out, "ing", "a-text", "b\n", [{"role": "raw", "content_id": _cid(a)}])
    c = _commit(out, "prep", "a-clean", "c\n", [{"role": "text", "content_id": _cid(b)}])
    r = R.retire_check(out, _cid(a))
    assert not r.ok and r.targets == [a]
    assert [(ch.path, ch.role) for ch in r.children] == [(b, "raw")]
    assert a.is_dir()  # 점검은 지우지 않는다
    r2 = R.retire_check(out, _cid(c))  # 잎은 은퇴할 수 있다
    assert r2.ok and r2.targets == [c] and r2.children == []


def test_retire_check_unknown_target_and_unreadable_manifest(tmp_path):
    out = tmp_path / "output"
    a = _commit(out, "ing", "a-raw", "a\n")
    r = R.retire_check(out, "merkle:sha256:" + "9" * 64)
    assert not r.ok and r.targets == []  # 없는 대상은 「통과」가 아니다
    bad = out / "ing" / "x-raw" / "000000000000"
    bad.mkdir(parents=True)
    (bad / M.MANIFEST_NAME).write_text("{broken", encoding="utf-8")
    r = R.retire_check(out, _cid(a))
    assert not r.ok and r.unreadable == [bad]  # 읽지 못한 manifest 를 건너뛰고 통과시키지 않는다


def test_retire_check_skips_underscore_dirs(tmp_path):
    out = tmp_path / "output"
    a = _commit(out, "ing", "a-raw", "a\n")
    (out / "_partial" / "x" / "y").mkdir(parents=True)
    (out / "_partial" / "x" / "y" / M.MANIFEST_NAME).write_text("{broken", encoding="utf-8")
    r = R.retire_check(out, _cid(a))
    assert r.ok and r.unreadable == []


def test_retire_main_exit_codes(tmp_path, capsys):
    out = tmp_path / "output"
    a = _commit(out, "ing", "a-raw", "a\n")
    _commit(out, "ing", "a-text", "b\n", [{"role": "raw", "content_id": _cid(a)}])
    assert R.main(["--output", str(out), _cid(a)]) == 1
    assert "a-text" in capsys.readouterr().out
    assert (
        R.main(["--output", str(out), str(a.parent.parent / "a-text")]) == 2
    )  # 산출물 디렉터리가 아님


# ── 은퇴 점검 화면 (ux-manager 재검 [7], 2026-10-16) ─────────────────────


def test_retire_main_infers_root_from_artifact_dir_without_pmodel_toml(
    tmp_path, monkeypatch, capsys
):
    """pmodel.toml 이 없어도 산출물 디렉터리를 주면 루트는 그 세 단계 위 — traceback 없이 판정한다."""
    out = tmp_path / "output"
    a = _commit(out, "ing", "a-raw", "a\n")
    monkeypatch.chdir(tmp_path)
    for k in ("PMODEL_CONFIG", "PMODEL_OUTPUT", "PMODEL_CORPUS", "PMODEL_WORK"):
        monkeypatch.delenv(k, raising=False)
    assert R.main([str(a)]) == 0
    assert str(out) in capsys.readouterr().out


def test_retire_main_without_root_is_input_error(tmp_path, monkeypatch, capsys):
    """음성 대조: content_id 만 주고 pmodel.toml·PMODEL_OUTPUT 이 없으면 끝 코드 2(입력 오류), 1(막힘)이 아니다."""
    monkeypatch.chdir(tmp_path)
    for k in ("PMODEL_CONFIG", "PMODEL_OUTPUT", "PMODEL_CORPUS", "PMODEL_WORK"):
        monkeypatch.delenv(k, raising=False)
    assert R.main(["merkle:sha256:" + "1" * 64]) == 2
    err = capsys.readouterr().err
    assert "--output" in err and "Traceback" not in err
    assert R.main(["--output", str(tmp_path / "없음"), "merkle:sha256:" + "1" * 64]) == 2


def test_retire_already_retired_is_distinguished(tmp_path, capsys):
    """음성 대조: 디렉터리는 지우고 장부 줄만 남은 판은 「이미 은퇴됨(vN)」(끝 코드 3), 처음 보는 값은 「막힘」(1)."""
    out = tmp_path / "output"
    a = _commit(out, "ing", "a-raw", "a\n")
    cid = _cid(a)
    shutil.rmtree(a)
    r = R.retire_check(out, cid)
    assert r.already_retired and r.retired == [(a.parent, 1)] and not r.ok
    assert R.main(["--output", str(out), cid]) == 3
    o = capsys.readouterr().out
    assert "이미 은퇴됨" in o and "장부 v1" in o
    assert R.main([str(a)]) == 3  # 지운 디렉터리 경로를 주어도 장부에서 찾는다
    assert R.main(["--output", str(out), "merkle:sha256:" + "9" * 64]) == 1
    assert "장부에도 없음" in capsys.readouterr().out


def test_retire_already_retired_with_child_is_blocked(tmp_path, capsys):
    """이미 은퇴한 판을 아직 가리키는 자식이 있으면 계보가 끊긴 상태 — 막힘(1)으로 알린다."""
    out = tmp_path / "output"
    a = _commit(out, "ing", "a-raw", "a\n")
    cid = _cid(a)
    _commit(out, "ing", "a-text", "b\n", [{"role": "raw", "content_id": cid}])
    shutil.rmtree(a)
    assert R.main(["--output", str(out), cid]) == 1
    assert "계보가 끊겨" in capsys.readouterr().out
