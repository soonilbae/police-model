# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: F401, N812 — 이름을 다시 내보내는 것이 목적(옛 `gencore.X` 호출·시험 import 호환), 모듈 한 글자 별칭(F·M)
"""호환 껍데기 — 옛 `gencore` 이름을 생성 엔진 사본(`_vendor/pmodel_gen`)에서 다시 내보낸다.

생성 엔진은 `packages/pmodel-gen` 정본의 기계 사본으로 옮겨 갔다(docs/design/generation-engine.md §E7·§E9.2 단계 1 — deepagents·langchain 을 뺌).
이 파일은 두 생성 도구(rephrase·qagen)에서 **바이트 같은** 껍데기다(옛 공용 사본 시험·`G.<이름>` 호출을 그대로 받으려고 — 단계 2 에서 호출부가 엔진 이름을 직접 쓰면 지움).
엔진은 `_frame`·manifest 사본·사실 검사 모듈을 import 하지 않으므로(§E2.4) 여기서 `bind` 로 넣는다.
"""

from __future__ import annotations

from . import _frame as F
from . import factcheck as FC
from ._vendor import manifest as M
from ._vendor import pmodel_gen as _core
from ._vendor.pmodel_gen import CELLS, CLEAN_RULE, GENCORE_VERSION, gencore_tree
from ._vendor.pmodel_gen.canon import (
    canonical,
    norm_cmp,
    sha_hex,
)
from ._vendor.pmodel_gen.cells.judge import (
    C1_SUMMARY_MAX,
    JUDGE_SAMPLING,
    QJ_CHECKLIST_V1,
    QJ_REASONS_V1,
    RJ_CHECKLIST_V1,
    RJ_CHECKLIST_V2,
    RJ_REASONS_V1,
    JudgeResult,
    c1_summary_text,
    check_judge,
    check_judge_snapped,
)
from ._vendor.pmodel_gen.cells.single import (
    run_single,
)
from ._vendor.pmodel_gen.cells.tool_loop import (
    LOOP_NAME,
    LOOP_VERSION,
    AgentRun,
    ToolSpec,
    run_agent,
)
from ._vendor.pmodel_gen.cleanup import (
    ANNOTATION_MARKS_V1,
    BOILERPLATE_HEADS_V1,
    BOILERPLATE_TAILS_V1,
    clean_generated,
    is_empty_form,
    is_refusal,
    think_leak,
)
from ._vendor.pmodel_gen.endpoint import (
    ENDPOINT_ENV,
    PAIRED_ENDPOINT_ENV,
    RESERVED_REQUEST_FIELDS,
    EndpointInfo,
    endpoint_from_env,
    extra_body_of,
    paired_choice,
)
from ._vendor.pmodel_gen.errors import (
    AuthFailure,
    GenError,
    TransportFailure,
)
from ._vendor.pmodel_gen.fake import (
    FakeEngine,
    FakeKnobs,
    _between,
)
from ._vendor.pmodel_gen.flow import (
    C1Result,
    GenAttempt,
    JudgeOutcome,
    UnitOutcome,
    c2_dict,
    run_state_machine,
    run_units,
)
from ._vendor.pmodel_gen.ledger import (
    CallCtx,
    CallLedger,
    CallResult,
    seed_for,
)
from ._vendor.pmodel_gen.measures import (
    gen_measures,
    pct,
    quantiles,
    secrets_problems,
    usage_of,
)
from ._vendor.pmodel_gen.output import (
    commit_outcomes,
)
from ._vendor.pmodel_gen.pack import (
    Skill,
    compose_system_prompt,
    load_skill,
)
from ._vendor.pmodel_gen.quotes import (
    QUOTE_SNAP_MIN,
    VERIFY_QUOTES_MAX,
    find_norm,
    norm1,
    snap_judge_quotes,
    snap_quote,
    verify_quote,
    verify_quotes,
    verify_quotes_tool,
)
from ._vendor.pmodel_gen.registry import (
    PURPOSES_OPEN,
    PURPOSES_RESERVED,
    PurposeSpec,
    check_purpose,
    purpose_spec,
    register_purpose,
)
from ._vendor.pmodel_gen.request import (
    call_key,
    http_body,
    normalize_request,
)
from ._vendor.pmodel_gen.transport import (
    Engine,
    EngineResult,
    HttpEngine,
    ReplayEngine,
    ReplaySetup,
    replay_setup,
)

_core.bind(frame=F, manifest=M, factcheck=FC)
