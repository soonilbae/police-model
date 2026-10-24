# vendored from: packages/pmodel-core/src/pmodel_core/access.py
# sha256: bb3e1802d85d0e4237569bdc23da313a1f7cbf31383790ef80c268c9e4980907
# SPDX-License-Identifier: Apache-2.0
"""봉인 평가 접근 — 도구 쪽 확인(spine.md §5.7). **사본 가능**: stdlib 만 import 한다(도구가 `_vendor/` 에 바이트 사본으로 둠).

평가 문항 산출물은 최상위 `access.json` = `{"tier": …}` 로 tier 를 가진다. 봉인 tier(gate_once·final_heldout) 입력을 받은 도구는
시작 전에 `verify` 를 부른다: spine 이 env 로 준 1회용 토큰의 파일이 있고 tier·문항이 맞고, `<hash>.<문항 id 12자>.used` 를 O_EXCL 로
만들 수 있어야(문항 산출물마다 한 번) 통과 — spine 밖 직접 호출·재사용 모두 실패. 절차적 봉인이지 암호학적 봉인이 아니다(D2-0030).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path

ACCESS_FILE = "access.json"
TIERS = ("easy", "main", "gate_once", "final_heldout")
SEALED = ("gate_once", "final_heldout")
TOKEN_ENV = "PMODEL_SEALED_TOKEN"
TOKENS_DIR = "_registry/access/tokens"
_TOKEN = re.compile(r"^[0-9a-f]{64}$")


class AccessDenied(RuntimeError):  # noqa: N818 — 계약 이름(spine.md §5.1)
    """봉인 입력을 열 권한이 없다 — 도구는 오류 `sealed_access_denied`(끝 코드 2)로 멈추고 manifest 를 쓰지 않는다."""


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def read_tier(artifact_dir: Path) -> str | None:
    """`access.json` 의 tier. 파일이 없으면 None(tier 없는 산출물). 모양이 틀리면 거부 — 「봉인 아님」으로 치지 않는다."""
    p = Path(artifact_dir) / ACCESS_FILE
    if not p.is_file():
        return None
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise AccessDenied(f"{p}: 읽지 못했다 — {e}") from e
    if not isinstance(doc, dict) or set(doc) != {"tier"} or doc["tier"] not in TIERS:
        raise AccessDenied(f"{p}: 모양은 {{\"tier\": {'|'.join(TIERS)}}} 하나다 (값 {doc!r})")
    return doc["tier"]


def verify(output_dir: Path, token: str | None, *, tier: str, suite_content_id: str) -> None:
    """토큰을 소비한다(한 번만). 어긋나면 AccessDenied — 도구는 그 자리에서 멈춘다."""
    if tier not in SEALED:
        raise AccessDenied(f"봉인 tier 가 아니다: {tier!r} (봉인: {', '.join(SEALED)})")
    if not token or not _TOKEN.match(token):
        raise AccessDenied(f"봉인 시험({tier})은 `pmodel run` 으로만 연다 — env {TOKEN_ENV} 에 spine 이 낸 토큰이 없다")
    base = Path(output_dir) / TOKENS_DIR / token_hash(token)
    try:
        grant = json.loads(base.with_suffix(".json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise AccessDenied(f"토큰 파일이 없거나 읽지 못했다 — spine 이 낸 토큰이 아니거나 다시 발급되어 무효가 됨: {e}") from e
    if grant.get("tier") != tier or suite_content_id not in (grant.get("suite_content_ids") or ()):
        raise AccessDenied(f"토큰이 이 입력을 열지 않는다: tier {grant.get('tier')!r}·문항 {grant.get('suite_content_ids')!r} "
                           f"≠ {tier!r}·{suite_content_id!r}")
    try:
        used = base.with_name(f"{base.name}.{suite_content_id.rsplit(':', 1)[-1][:12]}.used")   # 문항 산출물마다 하나
        fd = os.open(used, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as e:
        raise AccessDenied("이 문항은 이 토큰으로 이미 열었다 — 봉인 시험은 한 번만 연다(설계 §7)") from e
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump({"used": datetime.now(UTC).isoformat(timespec="seconds"), "pid": os.getpid(),
                   "suite_content_id": suite_content_id}, fh)
        fh.flush()
        os.fsync(fh.fileno())
