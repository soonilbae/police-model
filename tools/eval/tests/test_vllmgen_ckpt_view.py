# SPDX-License-Identifier: Apache-2.0
"""(respgen tests/test_vllm_ckpt_view.py 를 옮긴 것 — 생성 채점 render-7 의 vLLM 작업 프로세스) vLLM 작업 프로세스의 체크포인트 보기 폴더·주고받기 통로(D2-0650 ③ — 첫 GPU 실행 막힘).

사고: 반입 체크포인트는 model/(config.json·가중치)과 tokenizer/(config.json 없음)로 나뉘는데 vLLM 은 토크나이저 경로에서도
config.json 을 찾고(get_tokenizer → get_config), vLLM 기록기는 표준 출력(= JSON 줄 통로)에 써서 부르는 쪽이 JSONDecodeError 로 죽었다.
고침: 두 폴더를 심볼릭 링크로 모은 임시 폴더 하나를 model·tokenizer 로 넘김(build_ckpt_view) + fd 1 을 표준 오류로 돌리고 사본을 통로로(_protocol_stream).

GPU 를 쓰지 않는다. 실제 실행 환경(envs/infer-vllm) 인터프리터로 transformers·vLLM 이 보기 폴더를 읽는지 CPU 에서 확인(없으면 건너뜀).
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
from pmodel_eval.engines import vllmgen as V

SRC = Path(__file__).resolve().parents[1] / "src"
MODULE = "pmodel_eval.engines.vllmgen"
INFER_PY = Path(
    os.environ.get("PMODEL_INFER_VLLM_PY", "/DATA/police-model/envs/infer-vllm/bin/python")
)

#: 반입 체크포인트(model-ckpt.qwen3-4b-instruct) 의 실제 파일 이름 꼴 — 내용은 가짜 작은 파일
MODEL_FILES = (
    "config.json",
    "model-00001-of-00002.safetensors",
    "model-00002-of-00002.safetensors",
    "model.safetensors.index.json",
)
TOKENIZER_FILES = ("LICENSE", "merges.txt", "tokenizer.json", "tokenizer_config.json", "vocab.json")


def _ckpt(root: Path) -> Path:
    for n in MODEL_FILES:
        (root / "model").mkdir(parents=True, exist_ok=True)
        (root / "model" / n).write_text(f"model:{n}", encoding="utf-8")
    for n in TOKENIZER_FILES:
        (root / "tokenizer").mkdir(parents=True, exist_ok=True)
        (root / "tokenizer" / n).write_text(f"tokenizer:{n}", encoding="utf-8")
    return root


def _snapshot(root: Path) -> dict[str, tuple[int, str]]:
    return {
        str(p.relative_to(root)): (p.stat().st_mtime_ns, p.read_text(encoding="utf-8"))
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def test_view_4b_shape(tmp_path: Path) -> None:
    ck = _ckpt(tmp_path / "ck")
    before = _snapshot(ck)
    view = tmp_path / "view" / "ckpt"
    plan = V.build_ckpt_view(ck / "model", ck / "tokenizer", view)
    assert plan["skipped"] == {}
    assert plan["links"] == {
        **dict.fromkeys(TOKENIZER_FILES, "tokenizer"),
        **dict.fromkeys(MODEL_FILES, "model"),
    }
    assert sorted(p.name for p in view.iterdir()) == sorted(MODEL_FILES + TOKENIZER_FILES)
    for n, side in plan["links"].items():
        p = view / n
        assert p.is_symlink()
        assert Path(os.readlink(p)) == (ck / side / n).absolute()
        assert p.read_text(encoding="utf-8") == f"{side}:{n}"
    assert _snapshot(ck) == before  # 원본 체크포인트는 그대로


def test_name_rules(tmp_path: Path) -> None:
    ck = _ckpt(tmp_path / "ck")
    # ② 같은 이름은 tokenizer/ 가 이김 · ③ model/ 에만 있는 채팅 틀·토크나이저 계열은 넣지 않음 · ④ 그 밖은 model/ 에서
    (ck / "model" / "tokenizer_config.json").write_text("model-old-template", encoding="utf-8")
    (ck / "model" / "chat_template.jinja").write_text("model-template", encoding="utf-8")
    (ck / "model" / "special_tokens_map.json").write_text("{}", encoding="utf-8")
    (ck / "model" / "generation_config.json").write_text("{}", encoding="utf-8")
    (ck / "model" / "README.md").write_text("readme", encoding="utf-8")
    (ck / "model" / ".cache").mkdir()
    # ① 모델 몫이 tokenizer/ 에도 있되 바이트가 같으면 허용(model/ 것을 씀)
    (ck / "tokenizer" / "generation_config.json").write_text("{}", encoding="utf-8")
    view = tmp_path / "v"
    plan = V.build_ckpt_view(ck / "model", ck / "tokenizer", view)
    links = plan["links"]
    assert links["tokenizer_config.json"] == "tokenizer"
    assert (view / "tokenizer_config.json").read_text(
        encoding="utf-8"
    ) == "tokenizer:tokenizer_config.json"
    assert "chat_template.jinja" not in links and not (view / "chat_template.jinja").exists()
    assert "special_tokens_map.json" not in links
    assert set(plan["skipped"]) == {
        "tokenizer_config.json",
        "chat_template.jinja",
        "special_tokens_map.json",
        "generation_config.json",
    }
    assert links["generation_config.json"] == "model"
    assert (
        Path(os.readlink(view / "generation_config.json"))
        == (ck / "model" / "generation_config.json").absolute()
    )
    assert links["README.md"] == "model"
    assert ".cache" not in links


@pytest.mark.parametrize(
    ("mutate", "needle"),
    [
        (
            lambda ck: (ck / "tokenizer" / "config.json").write_text("other", encoding="utf-8"),
            "모델 몫 파일 config.json",
        ),
        (
            lambda ck: (ck / "tokenizer" / "x.safetensors").write_text("w", encoding="utf-8"),
            "모델 몫 파일 x.safetensors",
        ),
        (lambda ck: (ck / "model" / "config.json").unlink(), "config.json 이 없습니다"),
        (
            lambda ck: [
                (ck / "tokenizer" / n).unlink() for n in ("tokenizer.json", "tokenizer_config.json")
            ],
            "tokenizer.json·tokenizer_config.json 이 모두 없습니다",
        ),
    ],
)
def test_view_refuses(tmp_path: Path, mutate, needle: str) -> None:  # noqa: ANN001
    ck = _ckpt(tmp_path / "ck")
    mutate(ck)
    with pytest.raises(ValueError, match=needle):
        V.build_ckpt_view(ck / "model", ck / "tokenizer", tmp_path / "v")


def test_view_refuses_nonempty_dest_and_missing_dir(tmp_path: Path) -> None:
    ck = _ckpt(tmp_path / "ck")
    dest = tmp_path / "v"
    dest.mkdir()
    (dest / "stale").write_text("x", encoding="utf-8")
    with pytest.raises(ValueError, match="비어 있지 않습니다"):
        V.build_ckpt_view(ck / "model", ck / "tokenizer", dest)
    with pytest.raises(ValueError, match="토크나이저 폴더가 없습니다"):
        V.build_ckpt_view(ck / "model", ck / "nope", tmp_path / "v2")


def test_worker_uses_view_for_model_and_tokenizer() -> None:
    """작업 프로세스가 vLLM 에 원래 tokenizer/ 경로를 넘기지 않는다(사고 경로의 글자 대조)."""
    src = (SRC / "pmodel_eval" / "engines" / "vllmgen.py").read_text(encoding="utf-8")
    worker = src[src.index("class _Worker") :]
    assert 'tokenizer=req["tokenizer_dir"]' not in worker
    assert 'model=req["model_dir"]' not in worker
    assert "model=str(view)" in worker and "tokenizer=str(view)" in worker
    assert "from_pretrained(str(view)" in worker


# ── 주고받기 통로 ──

_GUARD = """
import json, os, sys
sys.path.insert(0, {src!r})
import importlib
mod = importlib.import_module({mod!r})
out = mod._protocol_stream() if sys.argv[1] == "guard" else sys.stdout
print("noise-from-print")
import logging; logging.basicConfig(stream=sys.stdout, level=logging.INFO); logging.getLogger("x").info("noise-from-log")
os.system("echo noise-from-child")
out.write(json.dumps({{"ok": True}}) + "\\n"); out.flush()
"""


@pytest.mark.parametrize("mode", ["guard", "noguard"])
def test_protocol_stream_keeps_channel_clean(tmp_path: Path, mode: str) -> None:
    script = tmp_path / "g.py"
    script.write_text(_GUARD.format(src=str(SRC), mod=MODULE), encoding="utf-8")
    r = subprocess.run(
        [sys.executable, "-I", str(script), mode],
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    )
    lines = r.stdout.splitlines()
    if mode == "guard":
        assert lines == ['{"ok": true}']
        assert "noise-from-print" in r.stdout + r.stderr and "noise-from-child" in r.stderr
    else:  # 음성 대조 — 막지 않으면 첫 줄이 JSON 이 아님(사고 재현)
        with pytest.raises(json.JSONDecodeError):
            json.loads(lines[0])


class _FakeProc:
    def __init__(self, reply: str) -> None:
        self.stdin = io.StringIO()
        self.stdout = io.StringIO(reply)

    def poll(self) -> int | None:
        return None


def test_call_reports_non_json_line() -> None:
    eng = object.__new__(V.VllmGenerator)
    eng._p = _FakeProc("INFO 11-23 vllm says hi\n")  # type: ignore[assignment]
    with pytest.raises(RuntimeError, match="JSON 이 아닌 줄"):
        eng._call("init")


# ── 실제 실행 환경에서 CPU 로 읽기 확인 ──

_READ = textwrap.dedent(
    """
    import json, sys, importlib
    from pathlib import Path
    sys.path.insert(0, sys.argv[1]); mod = importlib.import_module(sys.argv[2]); root = Path(sys.argv[3])
    from tokenizers import Tokenizer, models, pre_tokenizers
    vocab = {"<|im_start|>": 0, "<|im_end|>": 1, "[UNK]": 2, "user": 3, "assistant": 4, "형법": 5, "제250조": 6}
    tk = Tokenizer(models.WordLevel(vocab, unk_token="[UNK]")); tk.pre_tokenizer = pre_tokenizers.Whitespace()
    (root / "model").mkdir(parents=True); (root / "tokenizer").mkdir(parents=True)
    tk.save(str(root / "tokenizer" / "tokenizer.json"))
    tmpl = "{% for m in messages %}<|im_start|>{{ m['role'] }} {{ m['content'] }}<|im_end|>{% endfor %}"
    tmpl += "{% if add_generation_prompt %}<|im_start|>assistant{% endif %}"
    (root / "tokenizer" / "tokenizer_config.json").write_text(json.dumps({
        "tokenizer_class": "PreTrainedTokenizerFast", "chat_template": tmpl,
        "eos_token": "<|im_end|>", "unk_token": "[UNK]"}))
    (root / "tokenizer" / "LICENSE").write_text("license")
    (root / "model" / "config.json").write_text(json.dumps({
        "model_type": "qwen3", "architectures": ["Qwen3ForCausalLM"], "vocab_size": 7, "hidden_size": 8,
        "intermediate_size": 16, "num_hidden_layers": 1, "num_attention_heads": 1, "num_key_value_heads": 1,
        "head_dim": 8}))
    (root / "model" / "model.safetensors").write_bytes(b"")
    from transformers import AutoConfig, AutoTokenizer
    res = {}
    try:
        AutoConfig.from_pretrained(str(root / "tokenizer"), local_files_only=True); res["old_config"] = "read"
    except Exception as e:
        res["old_config"] = type(e).__name__
    view = root / "view"
    mod.build_ckpt_view(root / "model", root / "tokenizer", view)
    res["model_type"] = AutoConfig.from_pretrained(str(view), local_files_only=True).model_type
    a = AutoTokenizer.from_pretrained(str(root / "tokenizer"), local_files_only=True)
    b = AutoTokenizer.from_pretrained(str(view), local_files_only=True)
    msgs = [{"role": "user", "content": "형법 제250조"}]
    ra = a.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    rb = b.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    res["render_same"] = ra == rb; res["render"] = rb
    res["ids_same"] = a(ra, add_special_tokens=False)["input_ids"] == b(rb, add_special_tokens=False)["input_ids"]
    if sys.argv[4] == "vllm":
        from vllm.transformers_utils.config import get_config
        try:
            get_config(str(root / "tokenizer"), trust_remote_code=False); res["vllm_old"] = "read"
        except Exception as e:
            res["vllm_old"] = type(e).__name__
        res["vllm_view"] = get_config(str(view), trust_remote_code=False).model_type
    print(json.dumps(res, ensure_ascii=False))
    """
)


@pytest.mark.skipif(not INFER_PY.exists(), reason="실행 환경 envs/infer-vllm 없음")
def test_infer_env_reads_view_on_cpu(tmp_path: Path) -> None:
    script = tmp_path / "read.py"
    script.write_text(_READ, encoding="utf-8")
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": os.environ.get("HOME", ""),
        "CUDA_VISIBLE_DEVICES": "",
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "VLLM_NO_USAGE_STATS": "1",
    }
    r = subprocess.run(
        [str(INFER_PY), "-I", str(script), str(SRC), MODULE, str(tmp_path / "ck"), "vllm"],
        capture_output=True,
        text=True,
        timeout=600,
        env=env,
        cwd=tmp_path,
        check=False,
    )
    assert r.returncode == 0, r.stderr[-3000:]
    res = json.loads(r.stdout.strip().splitlines()[-1])
    # 음성 대조 — 고치기 전 경로(tokenizer/ 만)는 config 를 못 읽음
    assert res["old_config"] == "ValueError"
    assert res["vllm_old"] == "ValueError"
    assert res["model_type"] == "qwen3" and res["vllm_view"] == "qwen3"
    assert res["render_same"] and res["ids_same"]
    assert res["render"] == "<|im_start|>user 형법 제250조<|im_end|><|im_start|>assistant"


RESPGEN = (
    Path(__file__).resolve().parents[2]
    / "respgen"
    / "src"
    / "pmodel_respgen"
    / "engines"
    / "vllm.py"
)


def _block(p: Path) -> str:
    t = p.read_text(encoding="utf-8")
    return (
        t[t.index("#: 체크포인트 보기 폴더(build_ckpt_view)") : t.index("def _protocol_stream")]
        + t[
            t.index("def _protocol_stream") : t.index("\n\n\ndef ", t.index("def _protocol_stream"))
        ]
    )


@pytest.mark.skipif(not RESPGEN.exists(), reason="respgen 소스 없음")
def test_same_rules_as_respgen() -> None:
    """보기 폴더 이름 규칙·통로 떼어 내기는 respgen engines/vllm.py 와 글자 같음(두 도구 같은 방식 — 도구끼리 import 하지 않아 사본)."""
    here = SRC / "pmodel_eval" / "engines" / "vllmgen.py"
    assert _block(here) == _block(RESPGEN)
