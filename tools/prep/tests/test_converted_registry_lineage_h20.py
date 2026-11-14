# SPDX-License-Identifier: Apache-2.0
"""동일 raw의 정식 변환 MD 형제만 연구용 목록의 text와 연결한다."""

from pmodel_prep import regmod


def test_converted_md_accepts_text_sibling_with_exact_raw_parent(tmp_path, monkeypatch):
    head = {"inputs": [{"content_id": "text"}]}
    text = {"type": "text_jsonl", "parents": [{"role": "raw", "content_id": "raw-v1"}]}
    monkeypatch.setattr(regmod.A, "find_dir", lambda out, cid: tmp_path)
    monkeypatch.setattr(regmod.M, "read_manifest", lambda path: text)
    own = {
        "type": "md_docs",
        "producer": {"tool": "hwp2md"},
        "parents": [{"role": "raw", "content_id": "raw-v1"}],
    }
    assert regmod.lineage_ok(tmp_path, head, "md", own)
    own["parents"][0]["content_id"] = "raw-v2"
    assert not regmod.lineage_ok(tmp_path, head, "md", own)
    own["parents"][0]["content_id"] = "raw-v1"
    own["producer"]["tool"] = "unknown"
    assert not regmod.lineage_ok(tmp_path, head, "md", own)
    own["producer"]["tool"] = "hwp2md"
    own["type"] = "text_jsonl"
    assert not regmod.lineage_ok(tmp_path, head, "different-text", own)
