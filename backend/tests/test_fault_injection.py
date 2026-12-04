"""Failure-case suite (proposal T4.7 and the "Fault handling and recovery" acceptance criterion).

Each test runs a real federation in one process: Coordinator, UpdateIntake, the in-memory
transport, and four real ClientRuntime sites training SmsTaskSpec on tiny synthetic SMS
partitions. A FaultyTransport injects one failure, a ManualClock moves time past deadlines.
Every test checks that the run ends as the round rules say, without stopping, and that the
event and its reason are logged.

    slow client                      test_slow_client_is_dropped_and_its_late_update_rejected
    dropout before a round           test_client_offline_before_round_is_not_selected
                                     test_round_waits_while_too_few_clients_are_live
    dropout during a round           test_client_dropping_out_during_round_is_dropped_at_deadline
    too few clients (quorum)         test_round_fails_without_quorum_and_run_continues
    temporary connection failure     test_temporary_upload_failure_is_retried_once_counted
    lost answer to an upload         test_lost_upload_answer_is_resent_and_counted_once
    duplicate update                 test_second_update_for_same_round_is_rejected
    stale update                     test_update_for_closed_round_or_old_model_is_rejected
    reconnection in a later round    test_dropped_client_rejoins_in_later_round
    coordinator restart              test_coordinator_restart_while_collecting_resumes_run
                                     test_coordinator_crash_during_aggregation_resumes_run
"""

from __future__ import annotations

import csv
import uuid
from pathlib import Path

import pytest

from cfl.client.http import GatewayUnavailable
from cfl.client.runtime import ClientRuntime
from cfl.coordinator.config import RunConfig
from cfl.coordinator.coordinator import Coordinator, Step
from cfl.coordinator.intake import UpdateIntake
from cfl.coordinator.state import RoundState
from cfl.coordinator.state_store import InMemoryStateStore, ParticipantStatus, RunStatus
from cfl.core.serialization import sha256
from cfl.core.store import InMemoryModelStore
from cfl.protocol.messages import UpdateMetadata
from cfl.simulation.faults import FaultyTransport, ManualClock
from cfl.simulation.transport import InMemoryTransport
from cfl.tasks.text.spec import SmsTaskSpec

CLIENTS = [f"client_{i}" for i in range(4)]
DEADLINE_S = 60
LIVENESS_S = 30

HAM = ["see you at lunch", "ok call me later", "running late sorry", "thanks for dinner"]
SPAM = ["free prize call now", "win cash text claim", "urgent you won a reward"]


def _write_split(path: Path, rows: int, offset: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["label", "text"])
        for i in range(rows):
            if (i + offset) % 3 == 0:
                writer.writerow(["spam", f"{SPAM[(i + offset) % len(SPAM)]} {i}"])
            else:
                writer.writerow(["ham", f"{HAM[(i + offset) % len(HAM)]} {i}"])


@pytest.fixture
def repo_root(tmp_path: Path) -> Path:
    """Synthetic SMS partitions in the layout partition_text.py writes."""
    parts = tmp_path / "data" / "text" / "partitions" / "sms_spam"
    for index, client in enumerate(CLIENTS):
        for split, rows in (("train", 12), ("val", 6), ("test", 6)):
            _write_split(parts / client / f"{split}.csv", rows, offset=index)
    _write_split(parts / "test.csv", 9, offset=7)
    return tmp_path


def _config(
    num_rounds: int = 2, min_participants: int = 3, liveness_window_s: float | None = LIVENESS_S
) -> RunConfig:
    return RunConfig.model_validate(
        {
            "run": {"name": "fault-injection", "seed": 42, "mode": "simulation"},
            "task": {"name": "text", "data_dir": "data/text", "num_clients": len(CLIENTS)},
            "strategy": {"name": "fedavg"},
            "rounds": {
                "num_rounds": num_rounds,
                "client_fraction": 1.0,
                "min_participants": min_participants,
                "round_deadline_s": DEADLINE_S,
                "liveness_window_s": liveness_window_s,
                "max_num_samples": 100,
            },
            "client": {"local_epochs": 1, "batch_size": 8, "learning_rate": 0.01},
        }
    )


class Federation:
    """Coordinator + intake + four ClientRuntime sites, driven one step at a time."""

    def __init__(self, root: Path, tmp_path: Path, config: RunConfig):
        self.root = root
        self.clock = ManualClock()
        self.state = InMemoryStateStore()
        self.models = InMemoryModelStore()
        self.transport = FaultyTransport(self._new_coordinator())
        self.run_id = self.coordinator.start_run(config).run_id
        self.clients = {
            client: ClientRuntime(
                transport=self.transport,
                task=SmsTaskSpec(),
                client_id=client,
                client_version="cfl-client/test",
                dataset="sms_spam",
                partition_dir=root / "data" / "text" / "partitions" / "sms_spam" / client,
                state_dir=tmp_path / "sites" / client,
                poll_interval_s=0.0,
                seed=index,
                log=lambda _: None,
                sleep=lambda _: None,
            )
            for index, client in enumerate(CLIENTS)
        }
        for runtime in self.clients.values():
            runtime.register()

    @property
    def faults(self):
        return self.transport.faults

    def _new_coordinator(self) -> InMemoryTransport:
        self.coordinator = Coordinator(self.state, self.models, self.clock, repo_root=self.root)
        self.intake = UpdateIntake(self.state, self.models, self.clock)
        return InMemoryTransport(self.coordinator, self.intake, self.state, self.models)

    def restart_coordinator(self):
        """A new coordinator process over the same stores; the clients keep running."""
        self.transport.inner = self._new_coordinator()
        return self.coordinator.resume()

    def client_step(self, client: str) -> None:
        try:
            self.clients[client].step()
        except GatewayUnavailable:  # ClientRuntime.run() logs it and polls again later
            pass

    def clients_step(self) -> None:
        for client in self.clients:
            self.client_step(client)

    def step(self) -> Step:
        return self.coordinator.step(self.run_id)

    def round(self, round_id: int):
        return self.state.get_round(self.run_id, round_id)

    def statuses(self, round_id: int) -> dict[str, ParticipantStatus]:
        return {p.client_id: p.status for p in self.state.participants(self.run_id, round_id)}

    def events(self, event_type: str, **payload) -> list:
        return [
            e
            for e in self.state.events(self.run_id)
            if e.event_type == event_type and all(e.payload.get(k) == v for k, v in payload.items())
        ]

    def run_to_end(self, max_ticks: int = 30) -> RunStatus:
        """Clients and coordinator take turns; when only the deadline can move the run on,
        time jumps past it."""
        for _ in range(max_ticks):
            step = self.step()
            if step in (Step.COMPLETED, Step.RUN_FAILED, Step.IDLE):
                break
            self.clients_step()
            if self.step() is Step.COLLECTING:
                self.clock.advance(DEADLINE_S + 1)
        for _ in range(3):  # sites that are online fetch and verify the final model
            self.clients_step()
        return self.state.get_run(self.run_id).status

    def verified_final(self) -> set[str]:
        return {c for c, r in self.clients.items() if self.run_id in r.state.finals_verified}


@pytest.fixture
def federation(repo_root: Path, tmp_path: Path) -> Federation:
    return Federation(repo_root, tmp_path, _config())


def _open_first_round(fed: Federation) -> None:
    assert fed.step() is Step.OPENED
    assert fed.round(1).state is RoundState.COLLECTING


def _pass_deadline(fed: Federation) -> Step:
    fed.clock.advance(DEADLINE_S + 1)
    return fed.step()


def test_slow_client_is_dropped_and_its_late_update_rejected(federation):
    fed = federation
    _open_first_round(fed)
    fed.faults.hold_uploads.add("client_3")  # trains, but its update is late
    fed.clients_step()
    assert fed.step() is Step.COLLECTING  # still waiting for client_3

    assert _pass_deadline(fed) is Step.DONE  # 3 of 4 updates meet min_participants
    assert fed.statuses(1)["client_3"] is ParticipantStatus.DROPOUT
    assert fed.events("CLIENT_DROPOUT", reason_code="deadline_no_update")[0].client_id == (
        "client_3"
    )

    fed.faults.hold_uploads.clear()  # the late update arrives now
    fed.client_step("client_3")
    rejected = fed.events("UPDATE_REJECTED", reason_code="stale_round")
    assert [e.client_id for e in rejected] == ["client_3"]
    assert len(fed.state.updates(fed.run_id, 1)) == 3

    assert fed.run_to_end() is RunStatus.COMPLETED
    assert fed.statuses(2)["client_3"] is ParticipantStatus.UPDATE_ACCEPTED  # back in round 2
    assert fed.verified_final() == set(CLIENTS)


def _go_offline_before_round(fed: Federation, *clients: str) -> None:
    """The sites go down after registering; the others keep polling while the liveness
    window passes, so only the sites that went down are stale when the round opens."""
    fed.faults.offline.update(clients)
    fed.clock.advance(LIVENESS_S + 1)
    fed.clients_step()


def test_client_offline_before_round_is_not_selected(federation):
    """Proposal T4.6: a site that is down before the round starts is not selected (it has not
    polled within the liveness window) and the round proceeds with the remaining clients,
    without waiting for the deadline."""
    fed = federation
    _go_offline_before_round(fed, "client_2")
    _open_first_round(fed)
    assert "client_2" not in fed.statuses(1)
    opened = fed.events("ROUND_OPENED")[0].payload
    assert (opened["eligible"], opened["live"], opened["not_seen"]) == (4, 3, ["client_2"])

    fed.clients_step()
    assert fed.step() is Step.DONE  # all selected clients answered; no deadline wait
    assert fed.round(1).output_model_version == 1
    assert not fed.events("CLIENT_DROPOUT")
    assert fed.transport.upload_attempts["client_2"] == 0

    fed.faults.offline.clear()  # back online: once it polls again it is selected in round 2
    fed.client_step("client_2")
    assert fed.run_to_end() is RunStatus.COMPLETED
    assert fed.statuses(2)["client_2"] is ParticipantStatus.UPDATE_ACCEPTED


def test_round_waits_while_too_few_clients_are_live(federation):
    fed = federation
    _go_offline_before_round(fed, "client_0", "client_1")  # 2 live, min_participants 3
    assert fed.step() is Step.WAITING_FOR_CLIENTS
    assert fed.state.latest_round(fed.run_id) is None

    fed.faults.offline.discard("client_1")
    fed.clients_step()
    _open_first_round(fed)
    assert sorted(fed.statuses(1)) == ["client_1", "client_2", "client_3"]


def test_without_liveness_window_offline_client_is_dropped_at_deadline(
    repo_root: Path, tmp_path: Path
):
    """liveness_window_s: null turns the check off: selection uses eligibility only, so a
    site that is down is still selected and only dropped at the deadline."""
    fed = Federation(repo_root, tmp_path, _config(liveness_window_s=None))
    _go_offline_before_round(fed, "client_2")
    _open_first_round(fed)
    assert "client_2" in fed.statuses(1)
    fed.clients_step()
    assert fed.step() is Step.COLLECTING  # waits for client_2

    assert _pass_deadline(fed) is Step.DONE
    assert fed.statuses(1)["client_2"] is ParticipantStatus.DROPOUT
    assert fed.transport.upload_attempts["client_2"] == 0  # it never trained


def test_client_dropping_out_during_round_is_dropped_at_deadline(federation):
    fed = federation
    _open_first_round(fed)
    fed.faults.hold_uploads.add("client_1")
    fed.client_step("client_1")  # got the task and trained...
    fed.faults.offline.add("client_1")  # ...then the site went down before the upload
    for client in ("client_0", "client_2", "client_3"):
        fed.client_step(client)
    fed.client_step("client_1")

    assert _pass_deadline(fed) is Step.DONE
    assert fed.statuses(1)["client_1"] is ParticipantStatus.DROPOUT
    assert {u.client_id for u in fed.state.updates(fed.run_id, 1)} == {
        "client_0",
        "client_2",
        "client_3",
    }
    fed.faults.offline.clear()
    fed.faults.hold_uploads.clear()
    assert fed.run_to_end() is RunStatus.COMPLETED


def test_round_fails_without_quorum_and_run_continues(federation):
    fed = federation
    fed.faults.offline.update({"client_0", "client_1"})
    _open_first_round(fed)
    fed.clients_step()

    assert _pass_deadline(fed) is Step.FAILED  # 2 updates, min_participants 3
    round_1 = fed.round(1)
    assert round_1.state is RoundState.FAILED
    assert round_1.failure_reason == "quorum_not_met"
    assert fed.events("ROUND_FAILED", reason_code="quorum_not_met")
    assert fed.state.get_run(fed.run_id).model_version == 0  # global model unchanged

    fed.faults.offline.clear()
    assert fed.run_to_end() is RunStatus.COMPLETED
    assert fed.round(2).state is RoundState.DONE
    assert fed.state.get_run(fed.run_id).model_version == 1


def test_temporary_upload_failure_is_retried_once_counted(federation):
    fed = federation
    _open_first_round(fed)
    fed.faults.fail_uploads["client_0"] = 2  # two failed attempts, the third gets through
    for _ in range(3):
        fed.clients_step()

    assert fed.transport.upload_attempts["client_0"] == 3
    assert [u.client_id for u in fed.state.updates(fed.run_id, 1)].count("client_0") == 1
    assert fed.step() is Step.DONE  # all four reported before the deadline
    assert fed.run_to_end() is RunStatus.COMPLETED


def test_lost_upload_answer_is_resent_and_counted_once(federation):
    fed = federation
    _open_first_round(fed)
    fed.faults.lose_acks["client_0"] = 1  # accepted, but the client never hears it
    fed.clients_step()
    first = fed.state.find_update(fed.run_id, 1, "client_0")
    assert first is not None

    fed.client_step("client_0")  # resends the same update_id from its pending directory
    assert fed.events("UPDATE_RETRY_ACKNOWLEDGED")[0].client_id == "client_0"
    stored = [u for u in fed.state.updates(fed.run_id, 1) if u.client_id == "client_0"]
    assert [u.update_id for u in stored] == [first.update_id]
    assert fed.run_to_end() is RunStatus.COMPLETED


def _forged_update(fed: Federation, client: str, round_id: int, model_version: int):
    """A second, different update from a site: a bug, a replay, or a restarted site that lost
    its state directory."""
    weights = fed.models.get(fed.state.find_update(fed.run_id, 1, client).weights_path)
    meta = UpdateMetadata(
        run_id=fed.run_id,
        round_id=round_id,
        client_id=client,
        update_id=str(uuid.uuid4()),
        model_version=model_version,
        num_samples=12,
        checksum_sha256=sha256(weights),
        metrics={},
    )
    return fed.transport.upload_update(meta, weights)


def test_second_update_for_same_round_is_rejected(federation):
    fed = federation
    _open_first_round(fed)
    fed.client_step("client_0")

    ack = _forged_update(fed, "client_0", round_id=1, model_version=0)
    assert not ack.accepted and ack.reason == "duplicate_update"
    assert fed.events("UPDATE_REJECTED", reason_code="duplicate_update")
    assert len(fed.state.updates(fed.run_id, 1)) == 1  # one record per (run, round, client)
    assert fed.run_to_end() is RunStatus.COMPLETED


def test_update_for_closed_round_or_old_model_is_rejected(federation):
    fed = federation
    _open_first_round(fed)
    fed.clients_step()
    assert fed.step() is Step.DONE
    assert fed.step() is Step.OPENED  # round 2 collects on model v1

    closed = _forged_update(fed, "client_0", round_id=1, model_version=0)
    assert not closed.accepted and closed.reason == "stale_round"
    old_model = _forged_update(fed, "client_0", round_id=2, model_version=0)
    assert not old_model.accepted and old_model.reason == "model_version_mismatch"
    assert fed.events("UPDATE_REJECTED", reason_code="stale_round")
    assert fed.events("UPDATE_REJECTED", reason_code="model_version_mismatch")
    assert fed.state.updates(fed.run_id, 2) == []
    assert fed.run_to_end() is RunStatus.COMPLETED


def test_dropped_client_rejoins_in_later_round(federation):
    fed = federation
    fed.faults.offline.add("client_3")
    _open_first_round(fed)
    fed.clients_step()
    assert _pass_deadline(fed) is Step.DONE
    assert fed.statuses(1)["client_3"] is ParticipantStatus.DROPOUT

    fed.faults.offline.clear()  # the site reconnects
    assert fed.run_to_end() is RunStatus.COMPLETED
    assert fed.statuses(2)["client_3"] is ParticipantStatus.UPDATE_ACCEPTED
    assert len(fed.state.updates(fed.run_id, 2)) == 4
    assert "client_3" in fed.verified_final()


def test_coordinator_restart_while_collecting_resumes_run(federation):
    fed = federation
    _open_first_round(fed)
    for client in ("client_0", "client_1"):
        fed.client_step(client)

    resumed = fed.restart_coordinator()  # the process died; the gateway kept running
    assert [(r.round_id, r.round_state, r.ok) for r in resumed] == [
        (1, RoundState.COLLECTING, True)
    ]
    assert fed.events("COORDINATOR_RESUMED", round_state=RoundState.COLLECTING.value)

    for client in ("client_2", "client_3"):
        fed.client_step(client)
    assert fed.step() is Step.DONE  # updates accepted before the restart were kept
    assert len(fed.state.updates(fed.run_id, 1)) == 4
    assert fed.run_to_end() is RunStatus.COMPLETED
    assert fed.state.get_run(fed.run_id).model_version == 2  # resumed, not restarted from v0


def test_coordinator_crash_during_aggregation_resumes_run(federation, monkeypatch):
    fed = federation
    _open_first_round(fed)
    fed.clients_step()

    def crash(*args, **kwargs):
        raise SystemExit("coordinator killed while aggregating")

    monkeypatch.setattr(fed.coordinator, "_aggregate", crash)
    with pytest.raises(SystemExit):
        fed.step()
    assert fed.round(1).state is RoundState.AGGREGATING  # the transition was persisted

    resumed = fed.restart_coordinator()
    assert resumed[0].round_state is RoundState.AGGREGATING and resumed[0].ok
    assert fed.step() is Step.DONE  # aggregated again from the stored updates
    assert fed.round(1).output_model_version == 1
    assert fed.run_to_end() is RunStatus.COMPLETED
    assert fed.state.get_run(fed.run_id).model_version == 2
