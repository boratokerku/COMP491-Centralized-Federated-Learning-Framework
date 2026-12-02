"""Fault injection for the in-memory transport: the failure cases of proposal T4.7.

`FaultyTransport` wraps another Transport and, per client, makes calls fail the way a real
network or site fails. It raises `GatewayUnavailable`, the error the HTTPS transport raises once
its own retries are exhausted, so the real `ClientRuntime` handles it exactly as in production.

    offline         every call fails: the site is down or disconnected
    hold_uploads    the site trains but its upload does not get through (a straggler, or a
                    site that drops out after it received the task)
    fail_uploads    the next n uploads fail before reaching the gateway (temporary failure)
    lose_acks       the next n uploads reach the gateway but the answer is lost, so the client
                    cannot tell whether it was accepted and resends

`ManualClock` lets a test move time past a round deadline without waiting.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from cfl.client.http import GatewayUnavailable
from cfl.core.transport import Transport
from cfl.protocol.messages import (
    RegisterRequest,
    RegisterResponse,
    TaskAssignment,
    UpdateAck,
    UpdateMetadata,
)


class ManualClock:
    """A clock for Coordinator and UpdateIntake that only moves when told to."""

    def __init__(self, start: datetime | None = None):
        self.now = start or datetime(2026, 12, 1, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


@dataclass
class Faults:
    offline: set[str] = field(default_factory=set)
    hold_uploads: set[str] = field(default_factory=set)
    fail_uploads: Counter[str] = field(default_factory=Counter)
    lose_acks: Counter[str] = field(default_factory=Counter)


class FaultyTransport(Transport):
    """Delegates to `inner` unless a fault is set for the calling client. `inner` can be
    replaced, e.g. by a transport of a restarted coordinator, while the clients keep running."""

    def __init__(self, inner: Transport, faults: Faults | None = None):
        self.inner = inner
        self.faults = faults or Faults()
        self.upload_attempts: Counter[str] = Counter()

    def _check_online(self, client_id: str, call: str) -> None:
        if client_id in self.faults.offline:
            raise GatewayUnavailable(f"injected: {client_id} is offline ({call})")

    def register(self, request: RegisterRequest) -> RegisterResponse:
        self._check_online(request.client_id, "register")
        return self.inner.register(request)

    def poll_task(self, client_id: str) -> TaskAssignment | None:
        self._check_online(client_id, "poll_task")
        return self.inner.poll_task(client_id)

    def download_model(self, run_id: str, model_version: int) -> bytes:
        return self.inner.download_model(run_id, model_version)

    def upload_update(self, metadata: UpdateMetadata, weights: bytes) -> UpdateAck:
        client = metadata.client_id
        self.upload_attempts[client] += 1
        self._check_online(client, "upload_update")
        if client in self.faults.hold_uploads:
            raise GatewayUnavailable(f"injected: upload of {client} does not get through")
        if self.faults.fail_uploads[client] > 0:
            self.faults.fail_uploads[client] -= 1
            raise GatewayUnavailable(f"injected: temporary failure uploading for {client}")
        ack = self.inner.upload_update(metadata, weights)
        if self.faults.lose_acks[client] > 0:
            self.faults.lose_acks[client] -= 1
            raise GatewayUnavailable(f"injected: answer to {client}'s upload was lost")
        return ack

    def download_final_artifact(self, run_id: str):
        return self.inner.download_final_artifact(run_id)
