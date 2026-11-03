# SPDX-License-Identifier: Apache-2.0
"""H20 A8: 직접 도구 실행도 표본 승인 필요, 승인 값은 정체성 밖."""

import json

import test_pdf2md_digits_te as FX
from pmodel_pdf2md import digits as DG
from pmodel_pdf2md.params import DigitsParams


def test_missing_approval_refused_and_matching_sample_accepted(tmp_path):
    corpus, out, raw, md, _ = FX.build(tmp_path)
    proc, status, _ = FX.run_digits(
        tmp_path, md, raw, corpus, out, tag="no", over={"full_run_approval": None}
    )
    assert proc.returncode != 0
    assert status["error_type"] == "full_run_not_approved"
    proc, status, artifact = FX.run_digits(tmp_path, md, raw, corpus, out, tag="full")
    assert proc.returncode == 0, proc.stderr
    token = json.loads((tmp_path / "full_dir/params.json").read_text())["params"][
        "full_run_approval"
    ]
    body = DG.M.read_resolved_config(artifact / DG.M.RESOLVED_CONFIG_NAME)["body"]
    assert "full_run_approval" not in body["params"]
    for tag, over in [
        ("threshold", {"min_digits": 16}),
        ("missing", {"full_run_approval": "D2-0000@000000000000"}),
    ]:
        proc, status, _ = FX.run_digits(
            tmp_path, md, raw, corpus, out, tag=tag, over={"full_run_approval": token, **over}
        )
        assert proc.returncode != 0
        assert status["error_type"] == "full_run_not_approved"
    proc, _, repeated = FX.run_digits(
        tmp_path,
        md,
        raw,
        corpus,
        out,
        tag="again",
        over={"full_run_approval": token.replace("D2-0000", "D2-0001")},
    )
    assert proc.returncode == 0, proc.stderr
    assert repeated == artifact


def test_approval_omitted_from_identity(tmp_path):
    corpus, out, raw, md, _ = FX.build(tmp_path)
    # 정체 함수는 이미 확인한 입력과 엔진 판만 받는다. 사람 값은 같은 cache_ignore에서 빠진다.
    p = DigitsParams(md_in=md, raw=raw, limit=1)
    inputs = DG.Inputs()
    inputs.md_manifest = {"content_id": md["content_id"]}
    inputs.pdfium_version = "test"
    first = DG.identity(p, inputs)
    second = DG.identity(p.model_copy(update={"full_run_approval": "D2-0000@0123456789ab"}), inputs)
    assert first == second
