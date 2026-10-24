# SPDX-License-Identifier: Apache-2.0
"""pmodel_pdf2md — PDF 텍스트층 → 쪽 정보를 지킨 Markdown(md_docs).

설계: docs/design/architecture.md §4(pdf2md 행)·§5.5·§6.7, 도구 설명서: docs/tools/pdf2md.md.
spine(pmodel-core)을 import 하지 않는다(설계 §2.3 규칙 1). mineru 는 engine/worker.py 만 엔진 환경에서 import 한다.
"""

__version__ = "0.1.0"
TOOL = "pdf2md"
TOOL_VERSION = __version__
