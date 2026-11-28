# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: T201 — print 는 시험 출력 증거
"""봉인 예외 D2-0716 ②(docs/tools/ckpt.md §14.8) — 지시 모델의 BOS 접두 = 채팅 틀 머리. 구현자 몫의 최소 양성 시험.

가짜 지시 토크나이저(fx_bos_template.py — 후처리기는 BOS 를 붙이지 않고 틀 머리만 `{{ bos_token }}`)로 fetch → import 사슬을 돌림. GPU·네트워크 없음.
음성 대조·대역·postcheck 자기 인증 금지 시험은 시험자(GB-T) 몫 — 여기에 두지 않는다.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import ckpt_fx as FX  # noqa: E402
import fx_bos_template as BT  # noqa: E402
import gate_fx as GX  # noqa: E402
from pmodel_ckpt import cli, probes  # noqa: E402

REPO, REV = "pmodel-test/tiny-qwen-itbos", "f" * 40


def jr(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


def test_bos_record_source_only_for_template_head(tmp_path: Path):
    """checkpoint.json bos — source 칸은 틀 머리일 때만, conflict 는 설정 ↔ 빈 문자열 인코딩(틀 머리면 E = [])."""
    tc = tmp_path / "tokenizer_config.json"
    tc.write_text(json.dumps({"add_bos_token": False}), encoding="utf-8")
    files = {"tokenizer_config.json": tc}
    assert cli._bos_record([258], files, source=probes.BOS_SOURCE_TEMPLATE) == {
        "prefix_ids": [258],
        "add_bos_token": False,
        "conflict": False,
        "source": "chat_template_head",
    }
    # 출처 없음 = 판 2 그대로(칸 셋)
    assert cli._bos_record([258], files) == {
        "prefix_ids": [258],
        "add_bos_token": False,
        "conflict": True,
    }


@pytest.mark.slow
@pytest.mark.skipif(not FX.TRAIN_PY.exists(), reason="train-hf 인터프리터 없음")
def test_instruct_template_head_bos_prefix_import(fxm: Path, tmp_path: Path):
    """ⓑ 양성: 빈 문자열 인코딩 [] + 지시 모델 + 틀 머리 BOS → 접두 [258]·source·두 audit 칸, import 안 postcheck(재셈)·단독 postcheck 통과."""
    remote = tmp_path / "remote"
    BT.make_repo(
        fxm / "remote" / GX.REPO_QWEN.replace("/", "--") / GX.REV_QWEN,
        remote / REPO.replace("/", "--") / REV,
    )
    out, cache = tmp_path / "output", tmp_path / "cache"
    out.mkdir()
    entry = GX.model_entry(REPO, REV, name="itbos", kind="instruct", chat_template="from_tokenizer")
    mp = pytest.MonkeyPatch()
    try:
        rc, st = GX.run_fetch_inproc(
            mp,
            GX.FakeHub(remote, cache),
            entry,
            out,
            tmp_path / "runs" / "fetch",
            name="rcpt-itbos",
        )
    finally:
        mp.undo()
    assert rc == 0, st
    params = {
        "model": entry,
        "approved_receipt": GX.art_ref(out, out / st["receipt"], "rcpt-itbos"),
    }
    run = tmp_path / "runs" / "import"
    r = GX.run_ckpt(
        "import",
        params,
        out,
        run,
        cache,
        outputs={"tokenizer": "tok-itbos", "checkpoint": "ck-itbos"},
    )
    assert r.returncode == 0, (r.stdout[-500:], r.stderr[-3000:])
    st = FX.status(run)
    ck, tok = out / st["checkpoint"], out / st["tokenizer"]
    meta = jr(ck / "checkpoint.json")
    assert meta["bos"] == {
        "prefix_ids": [BT.BOS_ID],
        "add_bos_token": False,
        "conflict": False,
        "source": probes.BOS_SOURCE_TEMPLATE,
    }
    want = {"prefix_ids": [BT.BOS_ID], "source": probes.BOS_SOURCE_TEMPLATE}
    assert jr(ck / "tokenizer-audit.json")[probes.BOS_PREFIX_KEY] == want
    assert jr(tok / "tokenizer-audit.json")[probes.BOS_PREFIX_KEY] == want
    # tokenizer_line 은 audit 칸 밖 — 세 값 같음
    assert jr(tok / "manifest.json")["tokenizer_line"] == meta["tokenizer_line"]
    print("ⓑ 양성:", meta["bos"], "손실 비율", meta["roundtrip"]["nll_ratio"])
    # 단독 재검사(dev postcheck — 기록을 믿지 않고 산출 tokenizer/ + 정체성 params 로 다시 셈)
    for art in (ck, tok):
        p = subprocess.run(
            [str(FX.TRAIN_PY), "-m", "pmodel_ckpt", "postcheck", str(art)],
            env={
                **{k: v for k, v in os.environ.items() if not k.startswith("PMODEL_")},
                "PYTHONPATH": str(FX.ROOT / "tools" / "ckpt" / "src"),
                "HF_HUB_OFFLINE": "1",
                "TRANSFORMERS_OFFLINE": "1",
                "HF_HUB_CACHE": str(cache),
            },
            capture_output=True,
            text=True,
            check=False,
            timeout=900,
        )
        assert p.returncode == 0, (art.name, p.stdout[-1500:], p.stderr[-1500:])
