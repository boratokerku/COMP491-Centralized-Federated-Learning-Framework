# Final model delivery: test report (D8.3)

Tests: `backend/tests/test_final_model_delivery.py` (19 cases, all passing). Run them from
`backend/` with `pytest tests/test_final_model_delivery.py -v`.

## Setup

A bank (tabular) federation with four clients and two rounds runs in one process on small
synthetic partitions. The gateway application serves the result from the same in-memory state
and model stores. No real data is used.

## What was checked

| Requirement (proposal T8.4, api-spec 3.7) | Result |
|---|---|
| All four formats are served with a correct `X-Checksum-SHA256` and the run headers | Pass |
| A registered client downloads the model through the HTTPS transport class and reproduces the reference predictions | Pass |
| ONNX and the downloaded weights agree on records prepared by `BankTaskSpec` | Pass |
| A modified `model.onnx` fails verification | Pass |
| A stored file that does not match its checksum is not served (`500 integrity_error`) | Pass |
| No token, unknown token, disabled client and not-yet-registered client are refused (401/403) | Pass |
| Unfinished run (`409`), failed run, unknown run (`404`) and invalid format (`422`) | Pass |

## Findings for the team

1. **Fixed: a run with no successful round is now `FAILED`.** It used to end as `COMPLETED`
   with `model_version` 0 when every update was rejected and all rounds failed
   (`quorum_not_met`), and clients downloaded the untrained initial weights as the final model.
   The coordinator now marks such a run `FAILED` (`no_successful_round`, with each round's
   failure reason in the `RUN_FAILED` event) and packages no final model, so the gateway answers
   `404 no_final_model`. Checked by
   `test_run_without_any_successful_round_fails_and_delivers_no_model`.
2. **Any registered client can download any final model**, including one that did not take part
   in the run. This follows api-spec 3.7, but round models (`GET /model/{run_id}/{version}`)
   are limited to participants. To confirm that this is intended.

## Not covered

- The PostgreSQL client registry and state store (the test uses a stub registry and in-memory
  stores).
- TLS, mutual TLS and a real network connection.
- `POST /transfer`, which reads the database.
- The text task.
