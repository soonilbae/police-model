# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: PLC0415 — 시험 안에서 늦게 import
"""생성 도구 파일럿 선행 spine 몫(generation-common.md §G5.2·§G11 S-G6) — pmodel.toml 의 `[endpoints."<이름>"]`·`env_file`,
도구가 끝점 정보를 받는 길(env PMODEL_ENDPOINT + 인증 변수 하나), each_model `use = generator`(S-G7). 합성 입력만 — 끝점에 요청하지 않음."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from pmodel_core import config, eachmodel, errors, runner
from test_stage3_spine import CFG_M, _bundle, _doc, _fetch, _plans, _repo

smoke = pytest.importorskip("pmodel_testing.smoke")

SECRET = "sk-TEST-0123456789abcdef-never-in-records"  # pmodel: allow-secret — 시험용 가짜 값
EP = {
    "url": "http://host.invalid:8000/v1",
    "key_env": "PMODEL_KEY_ONE",
    "model": "vendor/model-one",
    "max_len": 131072,
}
FULL = {**EP, "max_concurrency": 8, "timeout_s": 300}


def _toml(root: Path, body: str) -> Path:
    p = root / "pmodel.toml"
    p.write_text(f'recipe = "tiny"\n{body}', encoding="utf-8")
    return p


def _ep_toml(**over) -> str:
    lines = "\n".join(f"{k} = {json.dumps(v)}" for k, v in {**EP, **over}.items())
    return f'[endpoints."m.one"]\n{lines}\n'


def _load(root: Path, p: Path):
    return config.load_settings(root, {"PMODEL_CONFIG": str(p)})


# ═══════════════════════════ pmodel.toml — 받는 것과 거부하는 것 ═══════════════════════════


def test_endpoints_and_env_file_accepted_with_defaults(tmp_path):
    s = _load(tmp_path, _toml(tmp_path, 'env_file = "keys/.env"\n' + _ep_toml()))
    e = s.endpoints["m.one"]  # 점 든 이름도 그대로(등록부 이름)
    assert (e.url, e.key_env, e.model, e.max_len) == (
        EP["url"],
        "PMODEL_KEY_ONE",
        EP["model"],
        131072,
    )
    assert (e.max_concurrency, e.timeout_s) == (8, 300)  # 문서 §G5.2 기본값
    assert e.public() == FULL
    assert (
        s.env_file == (tmp_path / "keys/.env").absolute() and s.env_file_explicit
    )  # pmodel.toml 기준


def test_env_file_defaults_to_dot_env_next_to_pmodel_toml_and_is_not_required(tmp_path):
    s = _load(tmp_path, _toml(tmp_path, ""))
    assert (
        s.env_file == (tmp_path / ".env").absolute()
        and not s.env_file_explicit
        and s.endpoints == {}
    )
    assert (
        config.endpoint_env(s, "m.one") == {}
    )  # 끝점 없음 = 아무것도 안 넣음(그 판단은 도구 precheck)


@pytest.mark.parametrize(
    ("body", "needle"),
    [
        (_ep_toml(timeout_s=0), "timeout_s"),
        (_ep_toml(timeout_s="300"), "timeout_s"),
        (_ep_toml(max_len=0), "max_len"),
        (_ep_toml(max_len=True), "max_len"),
        (_ep_toml(max_len="131072"), "max_len"),
        (_ep_toml(max_concurrency=0), "max_concurrency"),
        (_ep_toml(max_concurrency=2.5), "max_concurrency"),
        (_ep_toml(url="host.invalid:8000/v1"), "url"),
        (_ep_toml(url="ftp://host.invalid/v1"), "url"),
        (_ep_toml(url="http://user:" + SECRET + "@host.invalid/v1"), "url"),
        (_ep_toml(key_env="sk-abc123"), "key_env"),  # 변수 이름 자리에 키 값을 적은 경우
        (_ep_toml(key_env="lower_case"), "key_env"),
        (_ep_toml(key_env=""), "key_env"),
        (_ep_toml(model=""), "model"),
        (_ep_toml(token="x"), "모르는 키"),  # 닫힌 키 집합
        (
            '[endpoints."m.one"]\nurl = "http://h/v1"\nkey_env = "A"\nmodel = "m"\n',
            "max_len",
        ),  # 필수 빠짐
        ('endpoints = "x"\n', "endpoints"),
        ('[endpoints]\n"m.one" = "http://h/v1"\n', "표여야"),
        ('env_file = ""\n', "env_file"),
        ("env_file = 3\n", "env_file"),
        ("endpoint = 1\n", "모르는 키"),  # 오타는 조용히 지나가지 않음(OTHER_KEYS 규칙 유지)
    ],
)
def test_endpoint_and_env_file_shape_rejected_at_load(tmp_path, body, needle):
    p = _toml(tmp_path, body)
    with pytest.raises(errors.ConfigError) as ei:
        _load(tmp_path, p)
    assert needle in str(ei.value)
    assert SECRET not in str(ei.value)  # 주소에 키가 든 입력도 오류 글에 되풀이하지 않음


# ═══════════════════════════ 인증 변수 읽기 — 한 변수만, 값은 반환 env 에만 ═══════════════════════════


def _settings(root: Path, env_lines: str | None, *, explicit=True):
    p = _toml(root, ('env_file = "keys/.env"\n' if explicit else "") + _ep_toml())
    if env_lines is not None:
        (root / ("keys" if explicit else "")).mkdir(exist_ok=True)
        (root / ("keys/.env" if explicit else ".env")).write_text(env_lines, encoding="utf-8")
    return _load(root, p)


def test_endpoint_env_passes_public_json_and_only_the_named_variable(tmp_path):
    s = _settings(
        tmp_path,
        f"# 주석\nOTHER_KEY=other-value\nPMODEL_KEY_ONE='{SECRET}'\nPMODEL_KEY_TWO=second\n",
    )
    env = config.endpoint_env(s, "m.one")
    assert set(env) == {
        "PMODEL_ENDPOINT",
        "PMODEL_KEY_ONE",
    }  # 다른 줄(OTHER_KEY·KEY_TWO)은 넘기지 않음
    assert env["PMODEL_KEY_ONE"] == SECRET
    assert (
        json.loads(env["PMODEL_ENDPOINT"]) == FULL and SECRET not in env["PMODEL_ENDPOINT"]
    )  # 키 값 없음, 변수 이름만
    assert config.endpoint_env(s, "m-two") == {}  # 다른 이름은 받지 않음


@pytest.mark.parametrize(
    "text",
    [
        f"PMODEL_KEY_ONE={SECRET}",
        f'export PMODEL_KEY_ONE="{SECRET}"',
        f"PMODEL_KEY_ONE = {SECRET}  # 설명",
        f"PMODEL_KEY_ONE=old\nPMODEL_KEY_ONE={SECRET}",
    ],
)
def test_env_file_line_forms(tmp_path, text):
    assert (
        config.endpoint_env(_settings(tmp_path, text + "\n"), "m.one")["PMODEL_KEY_ONE"] == SECRET
    )


def test_with_secret_false_gives_only_the_public_json(tmp_path):
    env = config.endpoint_env(
        _settings(tmp_path, f"PMODEL_KEY_ONE={SECRET}\n"), "m.one", with_secret=False
    )
    assert set(env) == {"PMODEL_ENDPOINT"}


def test_variable_absent_from_file_leaves_outer_env_alone(tmp_path):
    env = config.endpoint_env(_settings(tmp_path, "OTHER=1\n"), "m.one")
    assert set(env) == {
        "PMODEL_ENDPOINT"
    }  # 도구 precheck(endpoint.key_present)가 바깥 env 까지 보고 판정


def test_explicit_env_file_missing_stops_but_default_missing_does_not(tmp_path):
    with pytest.raises(errors.ConfigError, match="keys"):  # env_file 을 적었는데 파일이 없음
        config.endpoint_env(_settings(tmp_path, None), "m.one")
    (tmp_path / "d").mkdir()
    s = _settings(tmp_path / "d", None, explicit=False)
    assert set(config.endpoint_env(s, "m.one")) == {
        "PMODEL_ENDPOINT"
    }  # 기본 .env 가 없음 = 오류 아님


# ═══════════════════════════ each_model 쓰임 generator (S-G7) ═══════════════════════════


def test_generator_use_is_allowed_and_carried_into_the_model_marker():
    assert "generator" in eachmodel.USES
    run = {
        "id": "g",
        "each_model": {"list": "base_model.candidates", "use": "generator"},
        "outputs": {"u": "units"},
    }
    out, probs = eachmodel.expand(
        _doc(("gen", {"tool": "t", "command": "generate", "runs": [run]})), CFG_M, "w"
    )
    assert probs == [] and {r["_model"]["use"] for r in out["stages"]["gen"]["runs"]} == {
        "generator"
    }


def test_unknown_use_still_rejected_and_message_lists_generator():
    bad = _fetch(each_model={"list": "base_model.candidates", "use": "generater"})
    msgs = [p.message for p in eachmodel.expand(_doc(bad), CFG_M, "w")[1]]
    assert len(msgs) == 1 and "generator" in msgs[0]


# ═══════════════════════════ 실행 — 도구가 끝점 정보를 받는 길 ═══════════════════════════


def _gen_repo(tmp_path: Path, extra_toml: str, env_file: str | None = None) -> Path:
    root = _repo(tmp_path)
    r = smoke.recipe_dir(root) / "recipe.yaml"
    r.write_text(
        r.read_text(encoding="utf-8").replace("use: candidate", "use: generator"), encoding="utf-8"
    )
    pp = (
        root / "tools/stub-a/src/pmodel_stub_a/params.py"
    )  # 이 tmp 사본의 stub 만: 실제 실행이 model 파라미터를 받게(선언은 _repo 가 함)
    pp.write_text(
        pp.read_text(encoding="utf-8").replace(
            "class MakeParams(BaseModel):\n    model_config = _STRICT\n",
            "class MakeParams(BaseModel):\n    model_config = _STRICT\n    model: dict[str, Any] | None = None\n",
        ),
        encoding="utf-8",
    )
    t = root / "pmodel.toml"
    t.write_text(t.read_text(encoding="utf-8") + extra_toml, encoding="utf-8")
    if env_file is not None:
        (root / ".env").write_text(env_file, encoding="utf-8")
    return root


def _leaks(root: Path, secret: str) -> list[str]:
    return [
        str(p.relative_to(root))
        for p in sorted(root.rglob("*"))
        if p.is_file() and secret.encode() in p.read_bytes()
    ]


def _run_fan(root: Path, tmp_path: Path, run_id: str):
    dump = tmp_path / f"env-{run_id}.json"
    keys = "PMODEL_ENDPOINT,PMODEL_KEY_ONE,OTHER_KEY"
    res = smoke.pmodel(
        root,
        "run",
        "fan",
        "--run",
        run_id,
        "--sample",
        "files:1",
        "--json",
        extra_env={"PMODEL_STUB_DUMP_ENV": str(dump), "PMODEL_STUB_DUMP_ENV_KEYS": keys},
    )
    return res, (json.loads(dump.read_text(encoding="utf-8")) if dump.is_file() else None)


def test_tool_gets_endpoint_json_and_one_variable_and_nothing_is_recorded(tmp_path):
    root = _gen_repo(tmp_path, _ep_toml(), f"PMODEL_KEY_ONE={SECRET}\nOTHER_KEY=other-secret\n")
    res, got = _run_fan(root, tmp_path, "m-one")
    assert res.rc == 0, res
    assert (
        got["PMODEL_KEY_ONE"] == SECRET and got["OTHER_KEY"] is None
    )  # 인증 파일의 다른 줄은 도구에 안 감
    assert json.loads(got["PMODEL_ENDPOINT"]) == FULL
    # 실행 기록(plan·params·events·status·로그)·manifest·장부 어디에도 키 값이 없음 — 값이 아니라 변수 이름만
    assert [x for x in _leaks(root, SECRET) if x != ".env"] == []  # .env 는 사람이 둔 원천 파일
    assert _leaks(root, "other-secret") == [".env"]
    assert SECRET not in res.stdout + res.stderr


def test_model_without_endpoint_gets_no_endpoint_env(tmp_path):
    root = _gen_repo(tmp_path, _ep_toml(), f"PMODEL_KEY_ONE={SECRET}\n")
    res, got = _run_fan(root, tmp_path, "m-two")  # 등록부 이름 m-two 는 끝점 표가 없음
    assert res.rc == 0, res
    assert got["PMODEL_ENDPOINT"] is None and got["PMODEL_KEY_ONE"] is None


def test_leak_scan_catches_a_planted_secret(tmp_path):
    """음성 대조 — 위 시험의 「키 값 없음」 검사가 실제로 잡는 장치임을 보인다(실행 기록 한 곳에 일부러 심으면 잡힘)."""
    root = _gen_repo(tmp_path, _ep_toml(), f"PMODEL_KEY_ONE={SECRET}\n")
    res, _ = _run_fan(root, tmp_path, "m-one")
    assert res.rc == 0, res
    assert [x for x in _leaks(root, SECRET) if x != ".env"] == []
    (smoke.attempts(root, "fan", "m-one")[0] / "stdout.log").write_text(
        f"oops {SECRET}\n", encoding="utf-8"
    )
    assert any(x.endswith("stdout.log") for x in _leaks(root, SECRET))


def test_endpoint_values_are_outside_run_key(tmp_path):
    root = _gen_repo(tmp_path, _ep_toml())

    def keys():
        return {i: (p.run_key, p.base_key) for i, p in _plans(_bundle(root), "fan").items()}

    k1 = keys()
    t = root / "pmodel.toml"
    t.write_text(
        t.read_text(encoding="utf-8")
        .replace("host.invalid:8000", "other.invalid:9000")
        .replace("model-one", "model-9"),
        encoding="utf-8",
    )
    assert keys() == k1
    t.write_text(
        t.read_text(encoding="utf-8").split("[endpoints")[0], encoding="utf-8"
    )  # 끝점 표를 지워도 같은 열쇠
    assert keys() == k1


def test_plan_marks_generator_use_and_ssh_never_carries_the_value(tmp_path):
    root = _gen_repo(tmp_path, _ep_toml(), f"PMODEL_KEY_ONE={SECRET}\n")
    b = _bundle(root)
    p = _plans(b, "fan")["m-one"]
    assert p.params["model"]["use"] == "generator" and p.params["model"]["name"] == "m.one"
    assert runner._endpoint_env(b, p, "local")["PMODEL_KEY_ONE"] == SECRET
    assert set(runner._endpoint_env(b, p, "ssh")) == {
        "PMODEL_ENDPOINT"
    }  # ssh 실행기는 env 를 원격 명령줄에 싣는다 — 값은 싣지 않음
    assert runner._endpoint_env(b, _plans(b, "fan")["m-two"], "local") == {}


def test_missing_explicit_env_file_stops_before_any_attempt(tmp_path):
    root = _gen_repo(tmp_path, 'env_file = "nope/.env"\n' + _ep_toml())
    res, got = _run_fan(root, tmp_path, "m-one")
    assert res.rc != 0 and got is None and "nope/.env" in res.stdout + res.stderr
    assert smoke.attempts(root, "fan", "m-one") == []  # attempt 디렉터리를 만들기 전에 멈춤


def test_paired_model_endpoint_is_passed_as_second_env(tmp_path):
    """파라미터 paired_models 가 이 모델의 짝을 가리키면 짝의 끝점도 PMODEL_PAIRED_ENDPOINT 로(교차 판정 — 2026-11-12). 짝이 없으면 그대로."""
    from types import SimpleNamespace

    two = _ep_toml() + '[endpoints."m-two"]\nurl = "http://host2.invalid:8000/v1"\nkey_env = "PMODEL_KEY_TWO"\nmodel = "vendor/model-two"\nmax_len = 8192\n'
    (tmp_path / ".env").write_text(f"PMODEL_KEY_ONE={SECRET}\nPMODEL_KEY_TWO={SECRET}2\n", encoding="utf-8")
    s = _load(tmp_path, _toml(tmp_path, two))
    b = SimpleNamespace(settings=s)
    plan = SimpleNamespace(tool="stub-a", command="make", params={"model": {"name": "m.one"}, "paired_models": {"m.one": "m-two", "m-two": "m.one"}})
    env = runner._endpoint_env(b, plan, "local")
    assert json.loads(env["PMODEL_ENDPOINT"])["model"] == "vendor/model-one"
    assert json.loads(env["PMODEL_PAIRED_ENDPOINT"])["model"] == "vendor/model-two"
    assert env["PMODEL_KEY_TWO"] == SECRET + "2" and env["PMODEL_KEY_ONE"] == SECRET
    assert set(runner._endpoint_env(b, plan, "ssh")) == {"PMODEL_ENDPOINT", "PMODEL_PAIRED_ENDPOINT"}  # 원격엔 값 없음
    solo = SimpleNamespace(tool="stub-a", command="make", params={"model": {"name": "m.one"}})
    assert "PMODEL_PAIRED_ENDPOINT" not in runner._endpoint_env(b, solo, "local")  # 음성 대조: 짝 파라미터 없으면 하나만


# ═══════════════════════════ 끝점 인증 꼴 gcp_service_account (§G5.5 ⑥ ⓔ · spine.md §5.24 판 2) ═══════════════════════════
# 판 2: gcp 표는 새 이름(`<등록부 이름>-vertex`)이고 `stands_for`·`tools`(+ 선택 `commands`)로 길을 고른다 — 이름으로 직접 잡히지 않음.
# 〔조율자 지시 · 설계 리뷰 20261205T083639Z ④〕 길 고르기는 (등록부 이름, 도구, **명령**) 단위 — respgen 의 qverify·qanswer 만 gcp 표, selfrw 등은 bearer.

GCP_URL = "https://aiplatform.googleapis.com/v1/projects/{project_id}/locations/global/endpoints/openapi"
GCP_NAME = "m.one-vertex"
GCP = {"url": GCP_URL, "auth": "gcp_service_account", "credentials_env": "PMODEL_CRED_ONE", "model": "vendor/model-one-maas", "max_len": 131072,
       "stands_for": "m.one", "tools": ["respgen"]}
MARK = "marker-cred-path-7c1f"  # 가짜 자격 증명 경로의 고유 표지(내용 없음 — 파일을 만들지도 않음)
VERIFY = {"tool": "respgen", "command": "qverify"}


def _gcp_toml(name: str = GCP_NAME, **over) -> str:
    merged = {k: v for k, v in {**GCP, **over}.items() if v is not None}  # 값이 None 이면 그 키를 뺌
    lines = "\n".join(f"{k} = {json.dumps(v)}" for k, v in merged.items())
    return f'[endpoints."{name}"]\n{lines}\n'


def _gcp_settings(root: Path, cred: str | None, *, over=None, file_var: bool = True, bearer: bool = True):
    (root / "keys").mkdir(exist_ok=True)
    (root / "keys/.env").write_text(f"PMODEL_CRED_ONE={cred}\nPMODEL_KEY_ONE=bearer-secret-x\n" if cred is not None and file_var else "OTHER=1\n", encoding="utf-8")
    return _load(root, _toml(root, 'env_file = "keys/.env"\n' + (_ep_toml() if bearer else "") + _gcp_toml(**(over or {}))))


def test_gcp_table_accepted_and_public_json_has_endpoint_name_and_no_key_env(tmp_path):
    e = _load(tmp_path, _toml(tmp_path, _gcp_toml())).endpoints[GCP_NAME]
    pub = e.public()
    assert "key_env" not in pub and pub["auth"] == "gcp_service_account" and pub["credentials_env"] == "PMODEL_CRED_ONE" and pub["endpoint_name"] == GCP_NAME
    assert set(pub) == {"endpoint_name", "url", "model", "max_len", "max_concurrency", "timeout_s", "auth", "credentials_env"}  # stands_for·tools·commands 는 안 넘김
    e2 = _load(tmp_path, _toml(tmp_path, _gcp_toml(serves_repo="vendor/model-one", list_models=False, commands=["qverify"]))).endpoints[GCP_NAME]
    assert e2.public()["serves_repo"] == "vendor/model-one" and e2.public()["list_models"] is False and "commands" not in e2.public()


def test_bearer_public_bytes_unchanged_and_new_keys_only_when_written(tmp_path):
    env = config.endpoint_env(_load(tmp_path, _toml(tmp_path, _ep_toml())), "m.one")["PMODEL_ENDPOINT"]
    assert env == ('{"key_env": "PMODEL_KEY_ONE", "max_concurrency": 8, "max_len": 131072, "model": "vendor/model-one", '
                   '"timeout_s": 300, "url": "http://host.invalid:8000/v1"}')  # 바이트 그대로(이 문자열은 이번 회차 전 판의 출력)
    assert "endpoint_name" not in env
    w = _load(tmp_path, _toml(tmp_path, _ep_toml(auth="bearer_env", serves_repo="x/y", list_models=False))).endpoints["m.one"].public()
    assert w == {**FULL, "auth": "bearer_env", "serves_repo": "x/y", "list_models": False}
    # 길 고르기에 도구·명령을 넘겨도(gcp 표가 같은 이름을 대신하지 않을 때) bearer 바이트는 같음
    s = _load(tmp_path, _toml(tmp_path, _ep_toml()))
    assert config.endpoint_env(s, "m.one", **VERIFY)["PMODEL_ENDPOINT"] == env


@pytest.mark.parametrize(
    ("body", "needle"),
    [
        (_gcp_toml(key_env="PMODEL_KEY_ONE"), "섞음"),  # gcp + key_env
        (_ep_toml(credentials_env="PMODEL_CRED_ONE"), "섞음"),  # bearer + credentials_env
        (_ep_toml(stands_for="x"), "섞음"),  # bearer + stands_for
        (_ep_toml(tools=["respgen"]), "섞음"),  # bearer + tools
        (_ep_toml(commands=["qverify"]), "섞음"),  # bearer + commands
        (_ep_toml(auth="oauth"), "auth"),
        (_ep_toml(auth=1), "auth"),
        (_gcp_toml(stands_for=None), "stands_for"),  # gcp 에 stands_for 빠짐
        (_gcp_toml(tools=None), "tools"),  # gcp 에 tools 빠짐
        (_gcp_toml(stands_for=GCP_NAME), "stands_for"),  # 표 이름과 같음
        (_gcp_toml(stands_for=""), "stands_for"),
        (_gcp_toml(stands_for=3), "stands_for"),
        (_gcp_toml(tools=[]), "tools"),
        (_gcp_toml(tools="respgen"), "tools"),
        (_gcp_toml(tools=["rephrase"]), "tools"),  # GCP_AUTH_TOOLS 밖
        (_gcp_toml(tools=["respgen", "eval"]), "tools"),
        (_gcp_toml(tools=["respgen", "respgen"]), "tools"),
        (_gcp_toml(commands=[]), "commands"),
        (_gcp_toml(commands=["selfrw"]), "commands"),  # 허용 명령 밖(끝점 교사)
        (_gcp_toml(commands=["qverify", "selfrw"]), "commands"),
        (_gcp_toml(commands="qverify"), "commands"),
        (_gcp_toml(list_models=True), "list_models"),  # gcp 는 false 만
        (_gcp_toml(list_models="no"), "list_models"),
        (_ep_toml(list_models=1), "list_models"),
        (_ep_toml(url="http://host.invalid/{project_id}/v1"), "자리표"),  # bearer 의 자리표
        (_ep_toml(url="http://host.invalid/{x}"), "자리표"),
        (_gcp_toml(credentials_env="/abs/path.json"), "credentials_env"),  # 변수 이름 자리에 경로
        (_gcp_toml(credentials_env="lower"), "credentials_env"),
        (_gcp_toml(serves_repo=""), "serves_repo"),
        (_gcp_toml(url=GCP_URL.replace("https", "http")), "허용"),
        (_gcp_toml(url=GCP_URL.replace("{project_id}", "{other}")), "허용"),
        (_gcp_toml(url=GCP_URL.replace("{project_id}", "my-real-project-123")), "허용"),  # 계정 식별자를 직접 적음
        (_gcp_toml(url="https://evil.example.com/v1/projects/{project_id}/locations/global/endpoints/openapi"), "허용"),
        (_gcp_toml(url="https://aiplatform.googleapis.com.evil.example/v1/projects/{project_id}/locations/global/endpoints/openapi"), "허용"),
        (_gcp_toml(url="https://evil-aiplatform.googleapis.com.x/v1/projects/{project_id}/locations/global/endpoints/openapi"), "허용"),
        (_gcp_toml(url="https://user:pw@aiplatform.googleapis.com/v1/projects/{project_id}/locations/global/endpoints/openapi"), "허용"),
        (_gcp_toml(url=GCP_URL.replace(".com/", ".com:8443/")), "허용"),
        (_gcp_toml(url=GCP_URL + "?redirect=http://evil"), "허용"),
        (_gcp_toml(url=GCP_URL.replace("endpoints/openapi", "endpoints/other")), "허용"),
        (_gcp_toml(url=GCP_URL.replace("/v1/", "/v1beta1/")), "허용"),
        (_gcp_toml(url=GCP_URL + "/../../x"), "허용"),
        (_gcp_toml(url=GCP_URL + "/./x"), "허용"),
        (_gcp_toml(credentials_env=None), "credentials_env"),  # 필수 빠짐
        # 같은 (등록부 이름, 도구, 명령)에 gcp 표 둘
        (_gcp_toml() + _gcp_toml("m.one-vertex-2"), "하나만"),
        (_gcp_toml(commands=["qverify"]) + _gcp_toml("m.one-vertex-2"), "하나만"),  # 하나는 전부(기본)·하나는 qverify — 겹침
    ],
)
def test_gcp_and_mixed_forms_rejected_at_load(tmp_path, body, needle):
    with pytest.raises(errors.ConfigError) as ei:
        _load(tmp_path, _toml(tmp_path, body))
    msg = str(ei.value)
    assert needle in msg and "my-real-project-123" not in msg and "pw@" not in msg and "evil" not in msg


def test_gcp_tables_for_different_names_or_disjoint_commands_coexist(tmp_path):
    two = _gcp_toml(commands=["qverify"]) + _gcp_toml("m.one-vertex-2", commands=["qanswer"]) + _gcp_toml("m.two-vertex", stands_for="m.two", credentials_env="PMODEL_CRED_TWO")
    s = _load(tmp_path, _toml(tmp_path, two))
    assert config.endpoint_for(s, "m.one", "respgen", "qverify").name == GCP_NAME  # 음성 대조: 겹치지 않으면 받음
    assert config.endpoint_for(s, "m.one", "respgen", "qanswer").name == "m.one-vertex-2"


@pytest.mark.parametrize("host", ["aiplatform.googleapis.com", "us-central1-aiplatform.googleapis.com", "europe-west4-aiplatform.googleapis.com"])
def test_gcp_url_allow_list_accepts_vertex_hosts_and_subpath(tmp_path, host):
    for u in (GCP_URL, GCP_URL + "/", GCP_URL + "/chat/completions"):
        assert _load(tmp_path, _toml(tmp_path, _gcp_toml(url=u.replace("aiplatform.googleapis.com", host, 1)))).endpoints[GCP_NAME].url


# ─── 길 고르기: (등록부 이름, 도구, 명령) → 표 ───


@pytest.mark.parametrize(
    ("name", "tool", "command", "want"),
    [
        ("m.one", "respgen", "qverify", GCP_NAME),
        ("m.one", "respgen", "qanswer", GCP_NAME),
        ("m.one", "respgen", "selfrw", "m.one"),  # 같은 도구의 끝점 교사 명령 = 기존 bearer 표(조율자 지시)
        ("m.one", "respgen", None, "m.one"),  # 명령을 모르면 gcp 를 주지 않음(안전 쪽)
        ("m.one", None, None, "m.one"),
        ("m.one", "rephrase", "make", "m.one"),
        ("m.one", "qagen", "make", "m.one"),
        ("m.one", "eval", "run", "m.one"),
        ("m.one", "respgen", "qverify-x", "m.one"),
        (GCP_NAME, "respgen", "qverify", None),  # gcp 표는 이름으로 직접 잡히지 않음
        (GCP_NAME, None, None, None),
        ("m.two", "respgen", "qverify", None),  # 어느 표도 없음
    ],
)
def test_route_picks_table_by_name_tool_and_command(tmp_path, name, tool, command, want):
    s = _load(tmp_path, _toml(tmp_path, _ep_toml() + _gcp_toml()))
    got = config.endpoint_for(s, name, tool, command)
    assert (got.name if got else None) == want
    env = config.endpoint_env(s, name, tool=tool, command=command, with_secret=False)
    assert (json.loads(env["PMODEL_ENDPOINT"]).get("endpoint_name", name) if env else None) == (want if want != "m.one" else "m.one")


def test_route_commands_key_narrows_and_default_is_all_allowed(tmp_path):
    s = _load(tmp_path, _toml(tmp_path, _ep_toml() + _gcp_toml(commands=["qverify"])))
    assert config.endpoint_for(s, "m.one", "respgen", "qverify").name == GCP_NAME
    assert config.endpoint_for(s, "m.one", "respgen", "qanswer").name == "m.one"  # commands 에 없음 → bearer


def test_route_without_bearer_table_gives_nothing_for_other_commands(tmp_path):
    s = _load(tmp_path, _toml(tmp_path, _gcp_toml()))
    assert config.endpoint_env(s, "m.one", tool="respgen", command="selfrw") == {}  # 끝점 표가 없음 = 도구 precheck 가 거부
    assert "PMODEL_ENDPOINT" in config.endpoint_env(s, "m.one", with_secret=False, **VERIFY)


def test_route_negative_control_widening_the_constant_changes_the_route(tmp_path, monkeypatch):
    """음성 대조 — 계약 상수에 selfrw 를 더하면(고치기 전 도구 단위 길 고르기와 같은 효과) selfrw 가 gcp 표를 받음: 시험이 길 고르기를 겨냥함."""
    s = _load(tmp_path, _toml(tmp_path, _ep_toml() + _gcp_toml()))
    assert config.endpoint_for(s, "m.one", "respgen", "selfrw").name == "m.one"
    monkeypatch.setattr(config, "GCP_AUTH_COMMANDS", {"respgen": ("qverify", "qanswer", "selfrw")})
    assert config.endpoint_for(s, "m.one", "respgen", "selfrw").name == GCP_NAME


def test_route_in_runner_for_model_and_paired_model(tmp_path):
    from types import SimpleNamespace

    two = _ep_toml() + _gcp_toml() + '[endpoints."m-two"]\nurl = "http://host2.invalid:8000/v1"\nkey_env = "PMODEL_KEY_TWO"\nmodel = "vendor/model-two"\nmax_len = 8192\n'
    _gcp_settings(tmp_path, "/outside/x.json")  # 인증 파일 만들기
    s = _load(tmp_path, _toml(tmp_path, 'env_file = "keys/.env"\n' + two))
    b = SimpleNamespace(settings=s)

    def plan(tool, command):
        return SimpleNamespace(tool=tool, command=command, params={"model": {"name": "m.one"}, "paired_models": {"m.one": "m-two"}})

    for tool, command, want in [("respgen", "qverify", GCP_NAME), ("respgen", "selfrw", "m.one"), ("rephrase", "make", "m.one")]:
        env = runner._endpoint_env(b, plan(tool, command), "local")
        pub = json.loads(env["PMODEL_ENDPOINT"])
        assert pub.get("endpoint_name", "m.one") == want and ("key_env" in pub) == (want == "m.one")
        assert json.loads(env["PMODEL_PAIRED_ENDPOINT"])["model"] == "vendor/model-two"  # 짝은 bearer 표 그대로
        assert ("PMODEL_CRED_ONE" in env) == (want == GCP_NAME) and ("PMODEL_KEY_ONE" in env) == (want == "m.one")


# ─── env_file 위치 규칙(§G5.2 정정) ───


@pytest.mark.parametrize("name", [".env", "keys/.env", "./.env", "a/b/.env"])
def test_env_file_inside_repo_is_allowed_only_as_dot_env(tmp_path, name):
    assert _load(tmp_path, _toml(tmp_path, f'env_file = "{name}"\n')).env_file_explicit


@pytest.mark.parametrize("name", ["auth.env", "keys/auth.env", "keys/../auth.env", ".env.local", "secrets.txt", "keys/env", "x/.env.bak"])
def test_env_file_inside_repo_with_other_name_rejected_without_echoing_path(tmp_path, name):
    with pytest.raises(errors.ConfigError) as ei:
        _load(tmp_path, _toml(tmp_path, f'env_file = "{name}"\n'))
    assert ".env" in str(ei.value) and name not in str(ei.value).replace(str(tmp_path), "") and "env_file" in str(ei.value)


def test_env_file_outside_repo_keeps_any_name(tmp_path, tmp_path_factory):
    out = tmp_path_factory.mktemp("outside")
    for name in ("auth.env", "cred.txt", ".env"):
        assert _load(tmp_path, _toml(tmp_path, f'env_file = "{out}/{name}"\n')).env_file == out / name


def test_env_file_symlink_does_not_dodge_the_rule(tmp_path, tmp_path_factory):
    out = tmp_path_factory.mktemp("outside")
    (out / ".env").write_text("X=1\n", encoding="utf-8")
    (tmp_path / "link.env").symlink_to(out / ".env")  # 저장소 안의 다른 이름(링크) → 거부
    with pytest.raises(errors.ConfigError):
        _load(tmp_path, _toml(tmp_path, 'env_file = "link.env"\n'))
    (tmp_path / "keys").mkdir()
    (out / "real.env").write_text("X=1\n", encoding="utf-8")
    (tmp_path / "keys/.env").symlink_to(out / "real.env")  # 저장소 밖 실제 파일을 .env 이름 링크로 — 이름 규칙 통과
    assert _load(tmp_path, _toml(tmp_path, 'env_file = "keys/.env"\n')).env_file_explicit


def test_env_file_rule_negative_control_default_dot_env_unchanged(tmp_path):
    """음성 대조 — 적지 않으면 기본 `.env`(옛 동작 그대로), 적은 이름이 .env 가 아니면 거부: 시험이 규칙을 겨냥함."""
    assert _load(tmp_path, _toml(tmp_path, "")).env_file == (tmp_path / ".env").absolute()
    with pytest.raises(errors.ConfigError):
        _load(tmp_path, _toml(tmp_path, 'env_file = "auth.env"\n'))


# ─── 자격 증명 경로 · 지금 사본 · 실행 ───


def _outside(tmp_path_factory) -> str:
    return str(tmp_path_factory.mktemp("outside") / f"{MARK}.json")  # 파일은 만들지 않음 — spine 은 열지 않는다


def test_gcp_credentials_path_checks_name_only_and_never_the_value(tmp_path, tmp_path_factory):
    out = _outside(tmp_path_factory)
    s = _gcp_settings(tmp_path, out)
    env = config.endpoint_env(s, "m.one", **VERIFY)
    assert env["PMODEL_CRED_ONE"] == out and set(env) == {"PMODEL_ENDPOINT", "PMODEL_CRED_ONE"}  # 파일이 없어도 spine 은 안 막음(읽기·권한은 도구 몫) · bearer 키는 안 감
    assert out not in env["PMODEL_ENDPOINT"] and "key_env" not in json.loads(env["PMODEL_ENDPOINT"])
    assert set(config.endpoint_env(s, "m.one", with_secret=False, **VERIFY)) == {"PMODEL_ENDPOINT"}  # ssh 실행기는 경로도 싣지 않음
    assert config.endpoint_env(_gcp_settings(tmp_path, out, file_var=False), "m.one", **VERIFY).keys() == {"PMODEL_ENDPOINT"}  # 변수 없음 = 도구가 endpoint_key_missing


@pytest.mark.parametrize("where", ["relative", "repo", "output", "work", "corpus", "repo_symlink", "dotdot"])
def test_gcp_credentials_path_rejected_without_echoing_the_value(tmp_path, where):
    s0 = _gcp_settings(tmp_path, "/x")
    inside = {"repo": tmp_path, "output": s0.output_dir, "work": s0.work_dir, "corpus": s0.corpus_dir}
    if where == "relative":
        val = f"keys/{MARK}.json"
    elif where == "repo_symlink":
        (tmp_path / "real").mkdir()
        (tmp_path.parent / f"{tmp_path.name}-link").symlink_to(tmp_path / "real")
        val = f"{tmp_path.parent}/{tmp_path.name}-link/{MARK}.json"
    elif where == "dotdot":
        val = f"{tmp_path}/work/../sub/{MARK}.json"
    else:
        val = f"{inside[where]}/{MARK}.json"
    with pytest.raises(errors.ConfigError) as ei:
        config.endpoint_env(_gcp_settings(tmp_path, val), "m.one", **VERIFY)
    assert "PMODEL_CRED_ONE" in str(ei.value) and MARK not in str(ei.value) and str(tmp_path) not in str(ei.value)
    config.endpoint_env(_gcp_settings(tmp_path, val), "m.one", with_secret=False, **VERIFY)  # ssh(값을 싣지 않음)는 검사하지 않음
    config.endpoint_env(_gcp_settings(tmp_path, val), "m.one", tool="respgen", command="selfrw")  # gcp 표가 안 가는 명령은 그 값을 보지도 않음


def test_gcp_credentials_path_from_outer_env_is_checked_too(tmp_path, monkeypatch):
    monkeypatch.setenv("PMODEL_CRED_ONE", f"relative/{MARK}.json")
    with pytest.raises(errors.ConfigError) as ei:
        config.endpoint_env(_gcp_settings(tmp_path, None), "m.one", **VERIFY)  # 인증 파일엔 없고 바깥 env 가 이김 — 그 값도 같은 검사
    assert MARK not in str(ei.value)


def test_gcp_credentials_check_negative_control(tmp_path, tmp_path_factory, monkeypatch):
    """음성 대조 — 경로 검사를 끄면(고치기 전 동작) 저장소 안 경로가 그대로 도구 env 로 간다는 것을 보인다: 시험이 실제로 검사기를 겨냥함."""
    val = f"{tmp_path}/keys/{MARK}.json"
    s = _gcp_settings(tmp_path, val)
    with pytest.raises(errors.ConfigError):
        config.endpoint_env(s, "m.one", **VERIFY)
    monkeypatch.setattr(config, "_check_credentials_path", lambda *a: None)
    assert config.endpoint_env(s, "m.one", **VERIFY)["PMODEL_CRED_ONE"] == val


def test_current_tool_copies_stop_on_gcp_table_with_endpoint_not_declared(tmp_path, monkeypatch):
    """지금 사본의 endpoint_from_env 는 key_env 가 없는 gcp 표를 시작 전에 거부한다(인증 머리 없는 요청이 나가지 않음 — §G5.5 ②)."""
    import importlib.util

    pub = json.dumps(_load(tmp_path, _toml(tmp_path, _gcp_toml())).endpoints[GCP_NAME].public())
    bear = json.dumps(_load(tmp_path, _toml(tmp_path, _ep_toml())).endpoints["m.one"].public())
    repo = Path(__file__).resolve().parents[3]
    src = repo / "tools/eval/src/pmodel_eval/served.py"
    if not src.is_file():
        pytest.skip("저장소 밖으로 복사된 시험(음성 대조 하네스) — 도구 사본 없음")
    spec = importlib.util.spec_from_file_location("_served_eval_copy", src)
    mod = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, mod)  # dataclass 가 자기 모듈을 찾음
    spec.loader.exec_module(mod)
    with pytest.raises(Exception, match="읽지 못합니다\\(KeyError\\)") as ei:
        mod.endpoint_from_env({"PMODEL_ENDPOINT": pub})
    assert ei.value.error == "endpoint_not_declared"
    assert mod.endpoint_from_env({"PMODEL_ENDPOINT": bear}).key_env == "PMODEL_KEY_ONE"  # 음성 대조: bearer 표는 통과


def _respgen_plan(root: Path):
    import dataclasses

    b = _bundle(root)
    return b, dataclasses.replace(_plans(b, "fan")["m-one"], tool="respgen", command="qverify")  # 실제 계획의 도구·명령만 바꿔 길 고르기를 겨냥


def test_gcp_run_passes_only_the_path_variable_and_records_nothing(tmp_path, tmp_path_factory):
    out = _outside(tmp_path_factory)
    root = _gen_repo(tmp_path, _gcp_toml(), f"PMODEL_CRED_ONE={out}\nOTHER_KEY=x\n")
    b, plan = _respgen_plan(root)
    env = runner._endpoint_env(b, plan, "local")
    assert env["PMODEL_CRED_ONE"] == out and "OTHER_KEY" not in env and "key_env" not in json.loads(env["PMODEL_ENDPOINT"])
    assert set(runner._endpoint_env(b, plan, "ssh")) == {"PMODEL_ENDPOINT"}  # 원격엔 경로도 안 감
    assert json.loads(env["PMODEL_ENDPOINT"])["endpoint_name"] == GCP_NAME
    # 같은 모델 이름의 다른 도구(stub-a 의 실제 run)는 gcp 표를 받지 않음 — 도구 env 에 끝점 정보도 경로도 없음
    res, got = _run_fan(root, tmp_path, "m-one")
    assert res.rc == 0, res
    assert got["PMODEL_ENDPOINT"] is None and got["PMODEL_KEY_ONE"] is None
    assert [x for x in _leaks(root, MARK) if x != ".env"] == [] and MARK not in res.stdout + res.stderr  # 비밀 출현 0(원천 .env 만 가짐)
    (smoke.attempts(root, "fan", "m-one")[0] / "stdout.log").write_text(f"oops {out}\n", encoding="utf-8")
    assert any(x.endswith("stdout.log") for x in _leaks(root, MARK))  # 음성 대조: 검사기는 심은 경로를 잡음


def test_gcp_path_inside_repo_stops_the_run_env_and_leaks_nothing(tmp_path):
    root = _gen_repo(tmp_path, _gcp_toml())
    (root / ".env").write_text(f"PMODEL_CRED_ONE={root}/keys/{MARK}.json\n", encoding="utf-8")  # 저장소 루트 안
    b, plan = _respgen_plan(root)
    with pytest.raises(errors.ConfigError) as ei:
        runner._endpoint_env(b, plan, "local")  # run 은 이 호출이 attempt 를 만들기 전에 일어남(runner.py 의 env 계산 자리)
    assert "PMODEL_CRED_ONE" in str(ei.value) and MARK not in str(ei.value)
    res, got = _run_fan(root, tmp_path, "m-one")  # stub 도구는 gcp 표를 받지 않으므로 이 경로는 보지도 않음 — 그래도 기록에 경로 없음
    assert res.rc == 0 and got["PMODEL_ENDPOINT"] is None
    assert [x for x in _leaks(root, MARK) if x != ".env"] == []
