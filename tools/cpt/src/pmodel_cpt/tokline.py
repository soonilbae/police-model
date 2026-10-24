# SPDX-License-Identifier: Apache-2.0
"""tokenizer_line 계산 규칙 판 `tokline-1`(docs/tools/ckpt.md §3 ②, 설계 §6.4 — OLMo-core `nn/hf/tokenizer.py` 의 PROBES·_semantics 이식).

정의(구현 절에 같은 문장 — 다른 도구가 사본을 둘 때 이 정의를 그대로 따른다):
- semantics_sha256 = sha256( canonical(tokenizer.json 을 JSON 으로 읽은 값) ) — canonical = 키 정렬·구분자 `,` `:`(공백 없음)·
  ensure_ascii=False 의 UTF-8 바이트
- special_token_ids = tokenizer.json `added_tokens` 가운데 `special = true` 인 것의 {content: id}
- eos_id = tokenizer_config.json 의 `eos_token`(문자열 또는 {content}) 의 id(added_tokens 먼저, 없으면 어휘) — 대화 끝 토큰
- doc_sep_id = 파라미터 `model.tokenizer.doc_sep_token`(문서 구분 토큰 — 사전학습 문서 끝, D2-0189 ⑩) 의 id(같은 찾기 규칙).
  line 에는 들지 않는다(line 은 토크나이저 파일의 함수 — 문서 구분 토큰은 등록부 값이라 audit·blend 에 따로)
- probes = PROBES_V1 의 문자열마다 `tokenizers.Tokenizer.from_file(tokenizer.json).encode(text, add_special_tokens=False).ids`
  를 canonical JSON 목록(`[1,2,3]`)으로 쓴 UTF-8 바이트의 sha256 hex = ids_sha256
- line = "sha256:" + sha256( semantics_sha256 + "\\n" + canonical(special_token_ids) + "\\n" + "\\n".join(ids_sha256…) ) — 전부 UTF-8
- vocab_size = added_tokens 를 포함한 어휘에서 가장 큰 id + 1(패딩하지 않음)

이 모듈은 import 때 tokenizers 를 부르지 않는다(공통 §A2). probe 인코딩만 함수 안에서 tokenizers 를 쓴다.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

RULE = "tokline-1"
#: 원천 발췌 없는 고정 문자열 — 한글 문장·한자·전각 구두점·이모지·영문·숫자·혼합(판을 바꾸면 RULE 을 올림).
PROBES_V1: tuple[str, ...] = (
    "경찰관은 국민의 생명과 신체 및 재산을 보호하기 위하여 직무를 수행한다.",
    "警察官職務執行法 第三條 不審檢問",
    "「가」『나』（다）【라】：；，。！？～",
    "🚓 👮 ✅ 🙂",
    "The quick brown fox jumps over the lazy dog.",
    "0123456789 3.14 1,000,000 2026-10-23 12:30",
    "제3조(불심검문) ① 경찰관은 ID AB-12에게 🚨 질문할 수 있다. OK?",
)
REQUIRED_FILES = ("tokenizer.json", "tokenizer_config.json")
OPTIONAL_FILES = (
    "vocab.json",
    "merges.txt",
    "chat_template.jinja",
    "special_tokens_map.json",
    "LICENSE",
)
AUDIT_KEYS = (
    "line",
    "semantics_sha256",
    "special_token_ids",
    "eos_id",
    "doc_sep_id",
    "vocab_size",
    "probes",
    "library",
    "source",
)


def canonical(obj: Any) -> bytes:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def semantics_sha256(tokenizer_json: dict[str, Any]) -> str:
    return sha(canonical(tokenizer_json))


def special_token_ids(tokenizer_json: dict[str, Any]) -> dict[str, int]:
    return {
        a["content"]: int(a["id"])
        for a in tokenizer_json.get("added_tokens") or []
        if a.get("special")
    }


def vocab_size(tokenizer_json: dict[str, Any]) -> int:
    ids = [int(v) for v in ((tokenizer_json.get("model") or {}).get("vocab") or {}).values()]
    ids += [int(a["id"]) for a in tokenizer_json.get("added_tokens") or []]
    return max(ids) + 1


def token_id(tokenizer_json: dict[str, Any], content: str | None) -> int | None:
    """토큰 문자열의 id — added_tokens 먼저, 없으면 어휘. 없으면 None."""
    if not isinstance(content, str):
        return None
    for a in tokenizer_json.get("added_tokens") or []:
        if a.get("content") == content:
            return int(a["id"])
    v = ((tokenizer_json.get("model") or {}).get("vocab") or {}).get(content)
    return int(v) if v is not None else None


def eos_id(tokenizer_json: dict[str, Any], tokenizer_config: dict[str, Any]) -> int | None:
    eos = tokenizer_config.get("eos_token")
    if isinstance(eos, dict):
        eos = eos.get("content")
    return token_id(tokenizer_json, eos)


def ids_sha256(ids: list[int]) -> str:
    return sha(canonical([int(i) for i in ids]))


def encode_probes(tokenizer_path: Path, texts: tuple[str, ...] | list[str]) -> list[dict[str, str]]:
    from tokenizers import Tokenizer  # noqa: PLC0415 — GPU 이미지에서만 있는 의존(docs/design/vertical-slice.md §A2)

    try:
        tok = Tokenizer.from_file(str(tokenizer_path))
    except Exception as e:  # noqa: BLE001 — tokenizers 는 Exception 만 던짐: 파일 결함을 값 오류로
        raise ValueError(f"tokenizer.json 을 읽지 못함 — {e}") from e
    return [
        {"text": t, "ids_sha256": ids_sha256(tok.encode(t, add_special_tokens=False).ids)}
        for t in texts
    ]


def line_of(semantics: str, specials: dict[str, int], probes: list[dict[str, str]]) -> str:
    body = (
        semantics
        + "\n"
        + canonical(specials).decode("utf-8")
        + "\n"
        + "\n".join(p["ids_sha256"] for p in probes)
    )
    return "sha256:" + sha(body.encode("utf-8"))


def library_version() -> str:
    import importlib.metadata  # noqa: PLC0415

    return importlib.metadata.version("tokenizers")


def build_audit(
    paths: dict[str, Path], *, repo: str, revision: str, doc_sep_token: str
) -> dict[str, Any]:
    """토크나이저 파일들(이름 → 경로 — HF 캐시든 복사본이든 바이트가 같음)에서 audit 전체를 만든다."""
    tj = json.loads(paths["tokenizer.json"].read_text(encoding="utf-8"))
    tc = json.loads(paths["tokenizer_config.json"].read_text(encoding="utf-8"))
    sem = semantics_sha256(tj)
    specials = special_token_ids(tj)
    probes = encode_probes(paths["tokenizer.json"], PROBES_V1)
    files = {n: sha(Path(p).read_bytes()) for n, p in sorted(paths.items())}
    return {
        "line": line_of(sem, specials, probes),
        "semantics_sha256": sem,
        "special_token_ids": specials,
        "eos_id": eos_id(tj, tc),
        "doc_sep_id": token_id(tj, doc_sep_token),
        "vocab_size": vocab_size(tj),
        "probes": probes,
        "library": {"name": "tokenizers", "version": library_version()},
        "source": {"repo": repo, "revision": revision, "files": files},
    }


def recompute_problems(
    tok_dir: Path, audit: dict[str, Any], manifest_line: str | None
) -> list[str]:
    """tokenizer.line_recomputes — 파일에서 line 을 다시 계산하면 audit.line = manifest.tokenizer_line."""
    probs = []
    try:
        tj = json.loads((tok_dir / "tokenizer.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"tokenizer.line_recomputes: tokenizer.json 을 읽지 못함 — {e}"]
    sem = semantics_sha256(tj)
    if sem != audit.get("semantics_sha256"):
        probs.append(
            "tokenizer.line_recomputes: semantics_sha256 이 파일에서 다시 계산한 값과 다름"
        )
    if special_token_ids(tj) != audit.get("special_token_ids"):
        probs.append(
            "tokenizer.line_recomputes: special_token_ids 가 파일에서 다시 계산한 값과 다름"
        )
    texts = [p.get("text") for p in audit.get("probes") or []]
    probes = encode_probes(tok_dir / "tokenizer.json", texts)
    if probes != audit.get("probes"):
        probs.append("tokenizer.line_recomputes: probe 인코딩(ids_sha256)이 audit 과 다름")
    line = line_of(sem, special_token_ids(tj), probes)
    if line != audit.get("line"):
        probs.append(
            f"tokenizer.line_recomputes: 다시 계산한 line {line} ≠ audit.line {audit.get('line')}"
        )
    if manifest_line is not None and audit.get("line") != manifest_line:
        probs.append(
            f"tokenizer.line_recomputes: audit.line {audit.get('line')} ≠ manifest.tokenizer_line {manifest_line}"
        )
    return probs


def probes_match_problems(tok_dir: Path, audit: dict[str, Any]) -> list[str]:
    """tokenizer.probes_match(cpt·eval·mix) — 이 인터프리터의 tokenizers 로 audit probe 를 다시 인코딩해 ids_sha256 이 같음(공통 §A8)."""
    texts = [p.get("text") for p in audit.get("probes") or []]
    if not texts:
        return ["tokenizer.probes_match: audit 에 probe 가 없음"]
    got = encode_probes(tok_dir / "tokenizer.json", texts)
    bad = [
        g["text"]
        for g, w in zip(got, audit["probes"], strict=True)
        if g["ids_sha256"] != w.get("ids_sha256")
    ]
    return (
        [f"tokenizer.probes_match: 다시 인코딩한 결과가 다른 probe {len(bad)}개(첫째 {bad[0]!r})"]
        if bad
        else []
    )
