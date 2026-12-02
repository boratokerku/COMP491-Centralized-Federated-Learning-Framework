"""Fault injection for the in-memory transport: the failure cases of proposal T4.7.

`FaultyTransport` wraps another Transport and, per client, makes calls fail the way a real
network or site fails. It raises `GatewayUnavailable`, the error the HTTPS transport raises once
its own retries are exhausted, so the real `ClientRuntime` handles it exactly as in production.

    hold_uploads    the site trains but its upload does not get through (a straggler, or a
                    site that drops out after it received the task)

`ManualClock` lets a test move time past a round deadline without waiting.
"""

from __future__ import annotations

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
    hold_uploads: set[str] = field(default_factory=set)


class FaultyTransport(Transport):
    """Delegates to `inner` unless a fault is set for the calling client."""

    def __init__(self, inner: Transport, faults: Faults | None = None):
        self.inner = inner
        self.faults = faults or Faults()

    def register(self, request: RegisterRequest) -> RegisterResponse:
        return self.inner.register(request)

    def poll_task(self, client_id: str) -> TaskAssignment | None:
        return self.inner.poll_task(client_id)

    def download_model(self, run_id: str, model_version: int) -> bytes:
        return self.inner.download_model(run_id, model_version)

    def upload_update(self, metadata: UpdateMetadata, weights: bytes) -> UpdateAck:
        client = metadata.client_id
        if client in self.faults.hold_uploads:
            raise GatewayUnavailable(f"injected: upload of {client} does not get through")
        return self.inner.upload_update(metadata, weights)

    def download_final_artifact(self, run_id: str):
        return self.inner.download_final_artifact(run_id)
