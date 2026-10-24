# SPDX-License-Identifier: Apache-2.0
"""partial 단위 시험(S2-A)."""

import json
import os
import subprocess
import sys

import pytest
from pmodel_core import partial as P

KEY = "sha256:" + "ab" * 32


def test_complete_then_done_and_resumed_from(tmp_path):
    p = P.Partial(tmp_path, KEY, "make")
    assert p.dir == tmp_path / "_partial" / ("ab" * 32) / "make"
    p.claim("c0", "s")
    p.write_file("c0.jsonl", b"x\n")
    p.complete("c0", "s", {"n": 1}, ["c0.jsonl"])
    q = P.Partial(tmp_path, KEY, "make")
    assert q.done("c0", "other") is None
    assert q.done("c0", "s")["n"] == 1
    assert (
        P.resumed_from(q).startswith("sha256:")
        and P.resumed_from(P.Partial(tmp_path, KEY, "x")) is None
    )
    assert q.done("c0", "s", verify=lambda r: False) is None


def test_done_refuses_missing_file_and_complete_refuses_unwritten(tmp_path):
    p = P.Partial(tmp_path, KEY, "make")
    p.write_file("a", b"1")
    p.complete("c", "s", {}, ["a"])
    (p.dir / "a").unlink()
    assert p.done("c", "s") is None
    with pytest.raises(FileNotFoundError):
        p.complete("d", "s", {}, ["never-written"])
    assert not p.receipt_path("d").exists()


def test_claim_by_live_other_process(tmp_path):
    p = P.Partial(tmp_path, KEY, "make")
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        rec = {
            "status": "started",
            "sig": "s",
            "claim_owner": other.pid,
            "claimed_epoch": __import__("time").time(),
        }
        p.receipt_path("c").write_text(json.dumps(rec))
        with pytest.raises(P.ClaimedElsewhere):
            p.claim("c", "s")
    finally:
        other.kill()
        other.wait()
    p.claim("c", "s")  # 죽은 pid 의 started receipt 는 막지 않음
    assert json.loads(p.receipt_path("c").read_text())["claim_owner"] == os.getpid()


def test_fail_and_bad_key(tmp_path):
    p = P.Partial(tmp_path, KEY, "make")
    p.fail("c", "s", "boom")
    assert p.done("c", "s") is None
    with pytest.raises(ValueError):
        P.Partial(tmp_path, "sha256:XYZ", "make")


def test_cleanup_removes_key_dir_only(tmp_path):
    p = P.Partial(tmp_path, KEY, "make")
    p.write_file("a", b"1")
    other = P.Partial(tmp_path, "sha256:" + "cd" * 32, "make")
    assert P.cleanup(tmp_path, KEY) is True and not p.root.exists() and other.root.exists()
    assert P.cleanup(tmp_path, KEY) is True  # 이미 없음
    with pytest.raises(ValueError):
        P.cleanup(tmp_path, "sha256:../..")
