"""Final model delivery over the gateway (proposal T8.4 / D8.3, planning/api-spec.md 3.7).

A real bank (tabular) federation runs in one process on tiny synthetic partitions; the gateway
then serves its final model from the same state and model stores. The client registry is a stub,
so the PostgreSQL registry itself is not covered here. No real data is used.
"""

from __future__ import annotations

import csv
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import onnxruntime as ort
import pytest
import torch
from fastapi.testclient import TestClient

from cfl.client.http import HttpTransport
from cfl.coordinator.config import RunConfig
from cfl.coordinator.coordinator import Coordinator
from cfl.coordinator.state_store import EventRecord, InMemoryStateStore, RunStatus
from cfl.core.artifact import (
    ARTIFACT,
    MANIFEST,
    MODEL_ONNX,
    MODEL_SAFETENSORS,
    ArtifactError,
    final_key,
    verify_artifact,
)
from cfl.core.serialization import bytes_to_state_dict, sha256
from cfl.core.store import InMemoryModelStore
from cfl.gateway.app import create_app
from cfl.gateway.clients import AuthError, ClientRecord, ClientStatus
from cfl.simulation.runner import run_simulation
from cfl.tasks.tabular.spec import BankTaskSpec

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = json.loads((ROOT / "planning" / "examples" / "bank_marketing_manifest.json").read_bytes())
RAW_RECORDS = [t["synthetic_raw_input"] for t in EXAMPLE["reference_tests"]]
CLIENTS = [f"client_{i}" for i in range(4)]
FORMATS = {
    "onnx": MODEL_ONNX,
    "safetensors": MODEL_SAFETENSORS,
    "artifact": ARTIFACT,
    "manifest": MANIFEST,
}


def _write_split(path: Path, rows: int, offset: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = [*RAW_RECORDS[0], "y"]
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, delimiter=";", extrasaction="ignore")
        writer.writeheader()
        for i in range(rows):
            raw = RAW_RECORDS[(i + offset) % len(RAW_RECORDS)]
            writer.writerow({**raw, "age": 20 + i, "y": "yes" if (i + offset) % 3 == 0 else "no"})


def _config(max_num_samples: int = 100) -> RunConfig:
    return RunConfig.model_validate(
        {
            "run": {"name": "final-model-delivery", "seed": 42, "mode": "simulation"},
            "task": {"name": "tabular", "data_dir": "data/tabular", "num_clients": len(CLIENTS)},
            "strategy": {"name": "fedavg"},
            "rounds": {
                "num_rounds": 2,
                "client_fraction": 1.0,
                "min_participants": 3,
                "round_deadline_s": 60,
                "max_num_samples": max_num_samples,
            },
            "client": {"local_epochs": 1, "batch_size": 8, "learning_rate": 0.01},
        }
    )


class _Registry:
    """Answers like ClientRegistry.authenticate, with one client per status."""

    def __init__(self):
        now = datetime.now(UTC)
        self.records = {
            token: ClientRecord(client_id, status, "cfl-client/test", "0.1", now, now, now)
            for token, client_id, status in (
                ("tok-participant", "client_0", ClientStatus.REGISTERED),
                ("tok-outsider", "bank-late", ClientStatus.REGISTERED),
                ("tok-approved", "bank-new", ClientStatus.APPROVED),
                ("tok-disabled", "bank-old", ClientStatus.DISABLED),
            )
        }

    def authenticate(self, token: str) -> ClientRecord:
        record = self.records.get(token)
        if record is None:
            raise AuthError(401, "invalid_token", "unknown token")
        if record.status is ClientStatus.DISABLED:
            raise AuthError(403, "client_disabled", "this client is disabled")
        return record


@pytest.fixture(scope="module")
def repo_root(tmp_path_factory) -> Path:
    """Synthetic bank partitions in the layout partition_tabular.py writes."""
    root = tmp_path_factory.mktemp("delivery")
    parts = root / "data" / "tabular" / "partitions" / "bank_marketing"
    for index, client in enumerate(CLIENTS):
        for split, rows in (("train", 18), ("val", 6), ("test", 6)):
            _write_split(parts / client / f"{split}.csv", rows, offset=index)
    _write_split(parts / "test.csv", 12, offset=1)
    return root


@pytest.fixture(scope="module")
def completed(repo_root):
    result = run_simulation(_config(), repo_root=repo_root)
    assert result.run.status is RunStatus.COMPLETED
    return result


def _gateway(state, models) -> TestClient:
    app = create_app(models=models, state_store=state, client_registry=_Registry())
    return TestClient(app, base_url="https://testserver")


def _get(gateway: TestClient, run_id: str, token: str | None = "tok-participant", **params):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return gateway.get(f"/model/{run_id}/final", params=params, headers=headers)


def _download(gateway: TestClient, run_id: str) -> tuple[dict[str, bytes], str]:
    """All four files through the real HTTPS transport, which checks X-Checksum-SHA256."""
    transport = HttpTransport("https://testserver", "tok-participant", client=gateway)
    # POST /transfer (the client's timing report) reads PostgreSQL, which this test has not.
    transport.report_transfer = lambda *args, **kwargs: None
    downloaded = transport.download_final_artifact(run_id)
    assert downloaded is not None
    return downloaded


@pytest.mark.parametrize("fmt", sorted(FORMATS))
def test_every_format_is_served_with_its_checksum_and_run_headers(completed, fmt):
    run = completed.run
    response = _get(_gateway(completed.state, completed.models), run.run_id, format=fmt)

    assert response.status_code == 200, response.text
    assert response.content == completed.models.get(final_key(run.run_id, FORMATS[fmt]))
    assert response.headers["x-checksum-sha256"] == sha256(response.content)
    assert response.headers["x-final-model-sha256"] == run.final_model_sha256
    assert response.headers["x-run-id"] == run.run_id
    assert response.headers["x-model-version"] == str(run.model_version)
    assert response.headers["x-manifest-version"] == run.manifest_version


def test_client_downloads_and_verifies_the_final_model(completed):
    run = completed.run
    files, onnx_sha = _download(_gateway(completed.state, completed.models), run.run_id)

    assert set(files) == set(FORMATS.values())
    assert onnx_sha == run.final_model_sha256 == sha256(files[MODEL_ONNX])
    descriptor = verify_artifact(files, onnx_sha)
    assert descriptor["run_id"] == run.run_id
    assert descriptor["model_version"] == run.model_version
    assert len(descriptor["reference_predictions"]) == len(RAW_RECORDS)


def test_downloaded_onnx_matches_downloaded_weights_on_bank_records(completed):
    """The bank prepares raw records with its own preprocessing: ONNX and PyTorch agree."""
    files, _ = _download(_gateway(completed.state, completed.models), completed.run.run_id)
    spec = BankTaskSpec()
    inputs = np.array([spec.preprocess(raw) for raw in RAW_RECORDS], dtype=np.float32)

    session = ort.InferenceSession(files[MODEL_ONNX], providers=["CPUExecutionProvider"])
    from_onnx = session.run(["logits"], {"input": inputs})[0]
    model = spec.build_model()
    model.load_state_dict(bytes_to_state_dict(files[MODEL_SAFETENSORS]))
    model.eval()
    with torch.no_grad():
        from_torch = model(torch.from_numpy(inputs)).numpy()

    np.testing.assert_allclose(from_onnx, from_torch, atol=1e-5)


def test_tampered_download_fails_verification(completed):
    files, onnx_sha = _download(_gateway(completed.state, completed.models), completed.run.run_id)
    onnx = files[MODEL_ONNX]
    tampered = {**files, MODEL_ONNX: onnx[:-1] + bytes([onnx[-1] ^ 1])}

    with pytest.raises(ArtifactError, match="checksum"):
        verify_artifact(tampered, onnx_sha)


def test_corrupt_stored_model_is_not_served(completed):
    run_id = completed.run.run_id
    models = InMemoryModelStore()
    for name in FORMATS.values():
        data = completed.models.get(final_key(run_id, name))
        models.put(final_key(run_id, name), b"corrupt" if name == MODEL_ONNX else data)

    response = _get(_gateway(completed.state, models), run_id, format="onnx")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "integrity_error"


@pytest.mark.parametrize(
    ("token", "status", "code"),
    [
        (None, 401, "missing_token"),
        ("tok-unknown", 401, "invalid_token"),
        ("tok-disabled", 403, "client_disabled"),
        ("tok-approved", 403, "not_registered"),
    ],
)
def test_unregistered_clients_are_refused(completed, token, status, code):
    response = _get(_gateway(completed.state, completed.models), completed.run.run_id, token)

    assert response.status_code == status
    assert response.json()["error"]["code"] == code


def test_registered_client_outside_the_run_also_gets_the_model(completed):
    """api-spec 3.7 grants access to every registered client, unlike the round models
    (GET /model/{run_id}/{version}), which are for participants only."""
    response = _get(
        _gateway(completed.state, completed.models), completed.run.run_id, "tok-outsider"
    )

    assert response.status_code == 200


def test_unfinished_run_has_no_download(repo_root):
    state, models = InMemoryStateStore(), InMemoryModelStore()
    run = Coordinator(state, models, repo_root=repo_root).start_run(_config())

    response = _get(_gateway(state, models), run.run_id)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "run_in_progress"


def test_failed_run_has_no_final_model(repo_root):
    state, models = InMemoryStateStore(), InMemoryModelStore()
    run = Coordinator(state, models, repo_root=repo_root).start_run(_config())
    now = datetime.now(UTC)
    state.update_run(
        run.run_id,
        EventRecord("RUN_FAILED", now, run.run_id, payload={"reason_code": "model_file_invalid"}),
        status=RunStatus.FAILED,
        failure_reason="model_file_invalid",
        completed_at=now,
    )

    response = _get(_gateway(state, models), run.run_id)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "no_final_model"


def test_run_without_any_successful_round_fails_and_delivers_no_model(repo_root):
    """Every site holds 18 training rows, so a cap of 1 rejects all updates and both rounds
    fail. No round committed a model, so the run FAILS and the untrained initial model v0 is
    never packaged or delivered as the final model."""
    result = run_simulation(_config(max_num_samples=1), repo_root=repo_root)
    run = result.run
    assert run.status is RunStatus.FAILED
    assert run.failure_reason == "no_successful_round"
    assert run.model_version == 0
    assert run.final_model_path is None
    assert result.verified_by == []

    failed = [e for e in result.state.events(run.run_id) if e.event_type == "RUN_FAILED"]
    assert [e.payload for e in failed] == [
        {
            "reason_code": "no_successful_round",
            "round_failures": {"1": "quorum_not_met", "2": "quorum_not_met"},
        }
    ]
    assert not any(e.event_type == "RUN_COMPLETED" for e in result.state.events(run.run_id))

    response = _get(_gateway(result.state, result.models), run.run_id, format="safetensors")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "no_final_model"


@pytest.mark.parametrize(
    ("run_id", "params", "status", "code"),
    [
        ("00000000-0000-4000-8000-000000000000", {}, 404, "unknown_run"),
        ("not-a-run", {}, 404, "unknown_run"),
        # The format is checked before the run is looked up.
        ("not-a-run", {"format": "pickle"}, 422, "invalid_format"),
    ],
)
def test_bad_requests(completed, run_id, params, status, code):
    response = _get(_gateway(completed.state, completed.models), run_id, **params)

    assert response.status_code == status
    assert response.json()["error"]["code"] == code
