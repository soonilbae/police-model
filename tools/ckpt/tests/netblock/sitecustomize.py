# SPDX-License-Identifier: Apache-2.0
"""시험용 — 하위 프로세스의 소켓 연결을 막는다(fetch 밖 명령은 네트워크 접근 0 이어야 함, CK-15). PYTHONPATH 에 이 디렉터리를 둠."""

import socket


def _blocked(*_a, **_k):
    raise OSError("시험: 네트워크 접근이 막혀 있음")


socket.socket.connect = _blocked  # type: ignore[method-assign]
socket.socket.connect_ex = _blocked  # type: ignore[method-assign]
socket.create_connection = _blocked  # type: ignore[assignment]
