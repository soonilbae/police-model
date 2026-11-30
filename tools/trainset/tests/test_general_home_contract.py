# SPDX-License-Identifier: Apache-2.0
"""§21 일반 변환의 실행 기계 독립성과 실제 산출 경로 누출 검사."""

import shutil

import pytest
import trainset_testlib as L
from pmodel_trainset import checks
from test_general_conversion_contract import SOURCE, inputs
import trainset_qafix as Q


def test_home_independent_records(tmp_path, monkeypatch):
    answer = "예시 디렉터리는 /home/user 입니다."
    rows = [
        Q.qa_rec(
            "qa:box:1",
            SOURCE,
            "free",
            "instruction",
            instruction="예시를 적으세요.",
            answer={"text": answer},
            doc_id="doc:box",
        )
    ]
    out = tmp_path / "output"
    params = inputs(out, rows=rows)
    shards = []
    for index, home in enumerate(("/home/another", "/home/user")):
        monkeypatch.setenv("HOME", home)
        # 재개 적중이 사후 검사를 가리지 않게 매번 새 산출 루트를 쓴다.
        root = tmp_path / f"case-{index}"
        shutil.copytree(out, root)
        rc, status, log = L.run("general", params, root, tmp_path / f"run-{index}")
        assert rc == 0, (home, status, log)
        directory = root / status["general_sft"]
        (row,) = L.records(root, status["general_sft"])
        assert row["messages"][-1]["content"] == answer
        (shard,) = (directory / "records").glob("*.zst")
        shards.append(shard.read_bytes())
        row["messages"][-1]["content"] = str(root / "private")
        L.F.write_sharded(directory / "records", [row])

        def require_path_failure():
            assert "trainset.no_absolute_paths" in {
                f.item for f in checks.postcheck(directory, out=root)
            }

        require_path_failure()
        with monkeypatch.context() as patch:
            patch.setattr(checks, "postcheck", lambda *args, **kwargs: [])
            with pytest.raises(AssertionError):
                require_path_failure()
    assert shards[0] == shards[1]
