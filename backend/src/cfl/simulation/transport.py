"""In-memory transport: simulated clients reach the coordinator's state through the same
interface (cfl.core.transport.Transport) that the HTTPS transport implements for real clients."""

from __future__ import annotations

from cfl.coordinator.aggregator import global_model_key
from cfl.coordinator.coordinator import Coordinator
from cfl.coordinator.intake import UpdateIntake
from cfl.coordinator.state_store import InMemoryStateStore
from cfl.core.store import ModelStore
from cfl.core.transport import Transport
from cfl.db.state_store import PostgresStateStore
from cfl.protocol import PROTOCOL_VERSION
from cfl.protocol.messages import (
    RegisterRequest,
    RegisterResponse,
    RoundKeysResponse,
    RoundKeySubmit,
    TaskAssignment,
    UnmaskSharesRequest,
    UnmaskSharesResponse,
    UnmaskStatusResponse,
    UpdateAck,
    UpdateMetadata,
)


class InMemoryTransport(Transport):
    def __init__(
        self,
        coordinator: Coordinator,
        intake: UpdateIntake,
        state: InMemoryStateStore | PostgresStateStore,
        models: ModelStore,
    ):
        self.coordinator = coordinator
        self.intake = intake
        self.state = state
        self.models = models

    def register(self, request: RegisterRequest) -> RegisterResponse:
        """Simulation shortcut: every simulated client runs the managed reference code, so it
        is made eligible for the running runs without a conformance report."""
        if request.protocol_version != PROTOCOL_VERSION:
            return RegisterResponse(accepted=False, reason="protocol_version_mismatch")
        for run in self.state.running_runs():
            self.state.mark_eligible(run.manifest_version, [request.client_id])
        self.coordinator.record_seen(request.client_id)
        return RegisterResponse(accepted=True)

    def poll_task(self, client_id: str) -> TaskAssignment | None:
        return self.coordinator.active_task(client_id)

    def download_model(self, run_id: str, model_version: int) -> bytes:
        return self.models.get(global_model_key(run_id, model_version))

    def upload_update(self, metadata: UpdateMetadata, weights: bytes) -> UpdateAck:
        return self.intake.submit(metadata, weights)

    def download_final_artifact(self, run_id: str) -> tuple[dict[str, bytes], str] | None:
        files = self.coordinator.final_artifact(run_id)
        if files is None:
            return None
        return files, self.state.get_run(run_id).final_model_sha256

    def submit_round_keys(self, submit: RoundKeySubmit) -> RoundKeysResponse:
        return self.coordinator.submit_round_keys(submit)

    def get_round_keys(self, run_id: str, round_id: int, client_id: str) -> RoundKeysResponse:
        return self.coordinator.get_round_keys(run_id, round_id, client_id)

    def get_unmask_status(self, run_id: str, round_id: int, client_id: str) -> UnmaskStatusResponse:
        return self.coordinator.get_unmask_status(run_id, round_id, client_id)

    def submit_unmask_shares(self, req: UnmaskSharesRequest) -> UnmaskSharesResponse:
        return self.coordinator.submit_unmask_shares(req)
