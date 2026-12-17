"""Demo control panel: one page that drives a distributed demo on this machine.

    backend/.venv/bin/python deploy/demo/panel.py        # opens http://127.0.0.1:8765

It runs the same commands as deploy/README.md: the Docker server stack, `cfl-admin` for the
site tokens, one `cfl-client run` process per site, the coordinator's `--start ... --no-serve`
and `cfl-report`. Site tokens, the exported Caddy CA and the client state live in
~/cfl-demo (or $CFL_DEMO_DIR). The page binds to 127.0.0.1 only and runs fixed commands; the
only inputs are a config name from backend/configs/demo_*.yaml and a site number.
"""

from __future__ import annotations

import atexit
import json
import os
import re
import signal
import ssl
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from collections import deque
from pathlib import Path

import uvicorn
import yaml
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse

REPO = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
DEMO_DIR = Path(os.environ.get("CFL_DEMO_DIR", Path.home() / "cfl-demo"))
CA_FILE = DEMO_DIR / "root.crt"
COMPOSE = ["docker", "compose", "-f", str(REPO / "deploy" / "docker-compose.yml")]
PORT = int(os.environ.get("CFL_PANEL_PORT", "8765"))
STRATEGY_ORDER = ["fedavg", "fedprox", "fedadam", "fednova", "fedmedian"]
STRATEGY_NAMES = {
    "fedavg": "FedAvg",
    "fedprox": "FedProx",
    "fedadam": "FedAdam",
    "fednova": "FedNova",
    "fedmedian": "FedMedian",
}

# task name -> (TaskSpec, partition folder, site id prefix)
TASKS = {
    "tabular": (
        "cfl.tasks.tabular.spec:BankTaskSpec",
        "data/tabular/partitions/bank_marketing",
        "bank",
    ),
    "text": ("cfl.tasks.text.spec:SmsTaskSpec", "data/text/partitions/sms_spam", "sms"),
}


def read_env() -> dict[str, str]:
    env: dict[str, str] = {}
    path = REPO / "deploy" / ".env"
    if path.exists():
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                env[key.strip()] = value.strip().strip("'\"")
    return env


ENV = read_env()


def _url(domain_key: str, default: str) -> str:
    port = ENV.get("CFL_HTTPS_PORT", "443") or "443"
    host = ENV.get(domain_key, default) or default
    return f"https://{host}" + ("" if port == "443" else f":{port}")


GATEWAY_URL = _url("CFL_GATEWAY_DOMAIN", "fl.localhost")
WEB_URL = _url("CFL_WEB_DOMAIN", "localhost")


def demo_configs() -> dict[str, dict]:
    """backend/configs/demo_*.yaml, ordered by task, then strategy, then security."""
    rows = []
    for path in (REPO / "backend" / "configs").glob("demo_*.yaml"):
        data = yaml.safe_load(path.read_text())
        privacy = data.get("privacy") or {}
        rows.append(
            {
                "name": path.name,
                "run_name": data["run"]["name"],
                "task": data["task"]["name"],
                "num_clients": data["task"]["num_clients"],
                "strategy": data["strategy"]["name"],
                "mu": data["strategy"].get("mu"),
                "server_lr": data["strategy"].get("server_lr"),
                "secure": bool(privacy.get("enabled")),
                "secagg": bool(privacy.get("secagg_enabled")),
                "rounds": data["rounds"],
            }
        )
    rows.sort(
        key=lambda c: (
            c["task"],
            STRATEGY_ORDER.index(c["strategy"]) if c["strategy"] in STRATEGY_ORDER else len(STRATEGY_ORDER),
            c["secure"],
            c["name"],
        )
    )
    return {c["name"]: c for c in rows}


# -- output of every process, in one numbered stream -------------------------------------------
_lines: deque[tuple[int, str, str]] = deque(maxlen=5000)
_seq = 0
_lock = threading.Lock()
_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")  # terminal colours in docker / onnxruntime output


def emit(source: str, text: str) -> None:
    global _seq
    with _lock:
        _seq += 1
        _lines.append((_seq, source, _ANSI.sub("", text).rstrip()))


class Proc:
    """A long-running child process whose output goes to the log stream."""

    def __init__(self, name: str, cmd: list[str], cwd: Path = REPO):
        self.name = name
        self.last = ""
        emit(name, "$ " + " ".join(cmd))
        self.popen = subprocess.Popen(
            cmd,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            env={**os.environ, "PYTHONUNBUFFERED": "1"},
            start_new_session=True,
        )
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        assert self.popen.stdout is not None
        for line in self.popen.stdout:
            self.last = _ANSI.sub("", line).rstrip()
            emit(self.name, line)
        emit(self.name, f"(process ended, exit code {self.popen.wait()})")

    @property
    def running(self) -> bool:
        return self.popen.poll() is None

    def stop(self) -> None:
        """Ctrl+C, as if the site's operator stopped it; killed if it does not exit."""
        if not self.running:
            return
        self.popen.send_signal(signal.SIGINT)
        try:
            self.popen.wait(timeout=8)
        except subprocess.TimeoutExpired:
            self.popen.kill()


procs: dict[str, Proc] = {}


def run_cmd(source: str, cmd: list[str], check: bool = True, quiet: bool = False) -> str:
    """Run a command to completion, streaming its output; return the output."""
    if not quiet:
        emit(source, "$ " + " ".join(cmd))
    result = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True, check=False)
    output = (result.stdout or "") + (result.stderr or "")
    if not quiet:
        for line in output.splitlines():
            emit(source, line)
    if check and result.returncode != 0:
        raise RuntimeError(f"{cmd[0]} ... exited with {result.returncode}")
    return output


# -- multi-step jobs (one at a time) -----------------------------------------------------------
job = {"name": None, "step": None, "error": None, "done": True}
_job_lock = threading.Lock()


def start_job(name: str, steps: list[tuple[str, callable]]) -> None:
    with _job_lock:
        if not job["done"]:
            raise HTTPException(409, f"'{job['name']}' is still running")
        job.update(name=name, step=None, error=None, done=False)

    def work() -> None:
        try:
            for label, fn in steps:
                job["step"] = label
                emit("panel", f"== {label}")
                fn()
            emit("panel", f"== {name}: done")
        except Exception as exc:  # noqa: BLE001 - shown on the page; the panel keeps running
            job["error"] = f"{job['step']}: {exc}"
            emit("panel", f"!! {job['error']}")
        finally:
            job["done"] = True

    threading.Thread(target=work, daemon=True).start()


def server_up(build: bool) -> None:
    profile = ["--profile", "web"] if (REPO / "frontend" / "Dockerfile").exists() else []
    run_cmd("panel", COMPOSE + profile + ["up", "-d"] + (["--build"] if build else []))
    follow_coordinator()


def export_ca() -> None:
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    for _ in range(30):  # Caddy creates its CA on first start
        out = subprocess.run(
            COMPOSE + ["exec", "-T", "caddy", "cat", "/data/caddy/pki/authorities/local/root.crt"],
            cwd=REPO,
            capture_output=True,
            check=False,
        )
        if out.returncode == 0 and out.stdout.startswith(b"-----BEGIN"):
            CA_FILE.write_bytes(out.stdout)
            emit("panel", f"CA certificate written to {CA_FILE}")
            return
        time.sleep(1)
    raise RuntimeError("could not read Caddy's CA certificate")


def wait_gateway() -> None:
    context = ssl.create_default_context(cafile=str(CA_FILE))
    for _ in range(60):
        try:
            with urllib.request.urlopen(f"{GATEWAY_URL}/health", context=context, timeout=3) as r:
                emit("panel", f"{GATEWAY_URL}/health -> {r.status} {r.read().decode()[:80]}")
                return
        except OSError:
            time.sleep(1)
    raise RuntimeError(f"gateway {GATEWAY_URL} did not answer /health")


def site_ids(config: dict) -> list[str]:
    prefix = TASKS[config["task"]][2]
    return [f"{prefix}-{i}" for i in range(config["num_clients"])]


def ensure_tokens(config: dict) -> None:
    """Approve each site once and keep its token in ~/cfl-demo/<site>/token.txt."""
    for client_id in site_ids(config):
        token_file = DEMO_DIR / client_id / "token.txt"
        if token_file.exists():
            emit("panel", f"{client_id}: token already present")
            continue
        token_file.parent.mkdir(parents=True, exist_ok=True)
        output = ""
        for command in ("add-client", "rotate-token"):  # rotate if the site already exists
            result = subprocess.run(
                COMPOSE + ["run", "--rm", "-T", "gateway", "cfl-admin", command, client_id],
                cwd=REPO,
                capture_output=True,
                text=True,
                check=False,
            )
            output = result.stdout.strip()
            if result.returncode == 0:
                break
        else:
            raise RuntimeError(f"cfl-admin could not approve {client_id}: {result.stderr.strip()}")
        fd = os.open(token_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(output.splitlines()[-1].strip())
        emit("panel", f"{client_id}: approved, token saved (not shown)")


def start_client(config: dict, index: int) -> None:
    spec, partitions, _ = TASKS[config["task"]]
    client_id = site_ids(config)[index]
    current = procs.get(client_id)
    if current is not None and current.running:
        return
    site = DEMO_DIR / client_id
    procs[client_id] = Proc(
        client_id,
        [
            sys.executable,
            "-m",
            "cfl.client",
            "run",
            "--server-url",
            GATEWAY_URL,
            "--client-id",
            client_id,
            "--task",
            config["task"],
            "--task-spec",
            spec,
            "--token-file",
            str(site / "token.txt"),
            "--partition-dir",
            str(REPO / partitions / f"client_{index}"),
            "--state-dir",
            str(site / "state"),
            "--ca-bundle",
            str(CA_FILE),
            "--seed",
            str(index),
        ],
    )


def start_clients(config: dict) -> None:
    for index in range(config["num_clients"]):
        start_client(config, index)


state: dict = {"run_id": None, "config": None, "comparison": None}


def start_run(config: dict) -> str | None:
    output = run_cmd(
        "panel",
        COMPOSE
        + [
            "run",
            "--rm",
            "-T",
            # The repository's configs, so a config added after the image was built runs too.
            "-v",
            f"{REPO / 'backend' / 'configs'}:/app/configs:ro",
            "coordinator",
            "python",
            "-m",
            "cfl.coordinator",
            "--models",
            "/models",
            "--start",
            f"configs/{config['name']}",
            "--no-serve",
        ],
    )
    match = re.search(r"started run ([0-9a-f-]{36})", output)
    if match:
        state["run_id"] = match.group(1)
        return match.group(1)
    return None


def psql(sql: str) -> str | None:
    user = ENV.get("POSTGRES_USER", "cfl") or "cfl"
    db = ENV.get("POSTGRES_DB", "cfl") or "cfl"
    try:
        out = subprocess.run(
            COMPOSE + ["exec", "-T", "postgres", "psql", "-U", user, "-d", db, "-At", "-c", sql],
            cwd=REPO,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def wait_run_finished(run_id: str, timeout_s: float = 3 * 3600) -> str:
    """Block until the run is no longer RUNNING; return its final status."""
    if not re.fullmatch(r"[0-9a-f-]{36}", run_id):
        raise RuntimeError(f"bad run id {run_id!r}")
    deadline = time.monotonic() + timeout_s
    last_rounds = None
    while time.monotonic() < deadline:
        row = psql(
            "select status || '|' || (select count(*) from rounds"
            f" where run_id = '{run_id}' and state in ('DONE', 'FAILED'))"
            f" from runs where run_id = '{run_id}'"
        )
        if row:
            status, rounds = row.split("|")
            if rounds != last_rounds:
                emit("panel", f"run {run_id[:8]}: {status}, {rounds} rounds closed")
                last_rounds = rounds
            if status != "RUNNING":
                return status
        time.sleep(5)
    raise RuntimeError(f"run {run_id[:8]} did not finish in time")


def comparison_configs(task: str) -> list[dict]:
    """The demo configs of a dataset: every strategy, each without and with security."""
    configs = [c for c in demo_configs().values() if c["task"] == task]
    if not configs:
        raise HTTPException(404, f"no demo configs for {task}")
    return configs


def run_comparison_entry(config: dict) -> None:
    start_clients(config)  # a site that was taken down earlier comes back for a fair comparison
    time.sleep(5)
    run_id = start_run(config)
    if run_id is None:
        raise RuntimeError(f"{config['name']}: the coordinator did not report a run id")
    state["comparison"]["run_ids"].append(run_id)
    status = wait_run_finished(run_id)
    emit("panel", f"{config['name']}: run {run_id[:8]} ended {status}")


def follow_coordinator() -> None:
    current = procs.get("coordinator")
    if current is None or not current.running:
        procs["coordinator"] = Proc(
            "coordinator",
            COMPOSE + ["logs", "-f", "--no-log-prefix", "--tail", "15", "coordinator"],
        )


# -- read-only views ---------------------------------------------------------------------------
def server_status() -> list[dict]:
    try:
        out = subprocess.run(
            COMPOSE + ["ps", "--all", "--format", "json"],
            cwd=REPO,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    text = out.stdout.strip()
    if not text:
        return []
    rows = json.loads(text) if text.startswith("[") else [json.loads(x) for x in text.splitlines()]
    return [
        {"service": r.get("Service"), "state": r.get("State"), "status": r.get("Status")}
        for r in rows
        if r.get("Service") != "migrate"
    ]


RUN_SQL = """
with latest as (select * from runs order by created_at desc limit 1)
select json_build_object(
  'run', (select json_build_object('run_id', run_id, 'name', name, 'status', status,
          'model_version', model_version, 'failure_reason', failure_reason,
          'num_rounds', config->'rounds'->>'num_rounds', 'task', config->'task'->>'name',
          'strategy', strategy, 'mu', config->'strategy'->'mu',
          'server_lr', config->'strategy'->'server_lr',
          'secure', coalesce((config->'privacy'->>'enabled')::boolean, false))
          from latest),
  'rounds', (select coalesce(json_agg(x order by x.round_id), '[]'::json) from (
      select ro.round_id, ro.state, ro.failure_reason,
        (select coalesce(json_agg(json_build_object('id', p.client_id, 'status', p.status)
                 order by p.client_id), '[]'::json)
           from round_participants p
          where p.run_id = ro.run_id and p.round_id = ro.round_id) as participants
      from rounds ro where ro.run_id = (select run_id from latest)) x),
  'clients', (select coalesce(json_agg(json_build_object('id', client_id, 'status', status,
          'seen_s', extract(epoch from now() - last_seen_at)) order by client_id), '[]'::json)
          from clients)
)
"""


def db_view() -> dict:
    user = ENV.get("POSTGRES_USER", "cfl") or "cfl"
    db = ENV.get("POSTGRES_DB", "cfl") or "cfl"
    try:
        out = subprocess.run(
            COMPOSE
            + ["exec", "-T", "postgres", "psql", "-U", user, "-d", db, "-At", "-c", RUN_SQL],
            cwd=REPO,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {}
    if out.returncode != 0 or not out.stdout.strip():
        return {}
    return json.loads(out.stdout.strip())


# -- HTTP API ----------------------------------------------------------------------------------
app = FastAPI()
CONTROL_HEADER = "x-cfl-panel"


@app.middleware("http")
async def require_control_header(request: Request, call_next):
    """Commands need a custom header. A page on another site cannot send one to 127.0.0.1
    without a CORS preflight, which this server never approves, so only this page and the
    website's proxy (/api/demo-panel) can drive the demo."""
    if request.method != "GET" and request.headers.get(CONTROL_HEADER) != "1":
        return JSONResponse({"detail": "missing X-CFL-Panel header"}, status_code=403)
    return await call_next(request)


def _config(name: str) -> dict:
    configs = demo_configs()
    if name not in configs:
        raise HTTPException(404, f"unknown config {name}")
    state["config"] = name
    return configs[name]


@app.get("/", response_class=HTMLResponse)
def page() -> str:
    return (HERE / "panel.html").read_text()


@app.get("/api/info")
def info() -> dict:
    return {
        "configs": list(demo_configs().values()),
        "gateway_url": GATEWAY_URL,
        "web_url": WEB_URL,
        "demo_dir": str(DEMO_DIR),
    }


@app.get("/api/status")
def status() -> dict:
    view = db_view()
    return {
        "job": job,
        "server": server_status(),
        "procs": {name: {"running": p.running, "last": p.last} for name, p in procs.items()},
        "db": view,
        "panel_run_id": state["run_id"],
        "config": state["config"],
        "comparison": state["comparison"],
    }


@app.get("/api/logs")
def logs(after: int = 0) -> dict:
    with _lock:
        lines = [{"n": n, "src": s, "text": t} for n, s, t in _lines if n > after]
    return {"lines": lines[-800:]}


@app.post("/api/logs/clear")
def clear_logs() -> dict:
    """Empty the log view. Line numbers keep counting, so open pages just see no new lines."""
    with _lock:
        _lines.clear()
    return {"ok": True}


@app.post("/api/demo/{config_name}")
def demo(config_name: str) -> dict:
    config = _config(config_name)
    start_job(
        "Demo",
        [
            ("Starting the server", lambda: server_up(build=False)),
            ("Exporting the CA certificate", export_ca),
            ("Waiting for the gateway", wait_gateway),
            ("Approving the sites", lambda: ensure_tokens(config)),
            ("Starting the sites", lambda: start_clients(config)),
            ("Waiting for the sites to connect", lambda: time.sleep(5)),
            ("Starting the run", lambda: start_run(config)),
        ],
    )
    return {"ok": True}


@app.post("/api/compare/{task}")
def compare(task: str) -> dict:
    """Run every demo config of one dataset back to back on the same sites, seed and
    partitions, so /app/compare can show FedAvg vs FedProx and the effect of security."""
    if task not in TASKS:
        raise HTTPException(404, task)
    configs = comparison_configs(task)
    first = configs[0]
    state["config"] = first["name"]
    state["comparison"] = {"task": task, "configs": [c["name"] for c in configs], "run_ids": []}
    steps = [
        ("Starting the server", lambda: server_up(build=False)),
        ("Exporting the CA certificate", export_ca),
        ("Waiting for the gateway", wait_gateway),
        ("Approving the sites", lambda: ensure_tokens(first)),
    ]
    for index, config in enumerate(configs, start=1):
        label = (
            f"Run {index}/{len(configs)}: "
            f"{STRATEGY_NAMES.get(config['strategy'], config['strategy'])}, "
            f"security {'on' if config['secure'] else 'off'}"
        )
        steps.append((label, lambda c=config: run_comparison_entry(c)))
    start_job("Comparison", steps)
    return {"ok": True}


@app.post("/api/server/{action}")
def server(action: str) -> dict:
    if action == "up":
        start_job("Server", [("Starting the server", lambda: server_up(build=False))])
    elif action == "build":
        start_job("Build", [("Building the images", lambda: server_up(build=True))])
    else:
        raise HTTPException(404, action)
    return {"ok": True}


@app.post("/api/clients/{config_name}/{index}/{action}")
def client(config_name: str, index: int, action: str) -> dict:
    config = _config(config_name)
    if not 0 <= index < config["num_clients"]:
        raise HTTPException(404, "no such site")
    client_id = site_ids(config)[index]
    if action == "start":
        if not (DEMO_DIR / client_id / "token.txt").exists() or not CA_FILE.exists():
            raise HTTPException(409, "run 'Start demo' first to prepare the certificate and tokens")
        start_client(config, index)
    elif action == "stop":
        proc = procs.get(client_id)
        if proc is not None:
            emit("panel", f"{client_id}: Ctrl+C (site goes down)")
            threading.Thread(target=proc.stop, daemon=True).start()
    else:
        raise HTTPException(404, action)
    return {"ok": True}


@app.post("/api/run/{config_name}")
def run(config_name: str) -> dict:
    config = _config(config_name)
    start_job("Run", [("Starting the run", lambda: start_run(config))])
    return {"ok": True}


@app.post("/api/report/{run_id}")
def report(run_id: str) -> dict:
    if not re.fullmatch(r"[0-9a-f-]{36}", run_id):
        raise HTTPException(422, "bad run id")
    start_job(
        "Report",
        [
            (
                "Generating the report",
                lambda: run_cmd(
                    "panel", COMPOSE + ["run", "--rm", "-T", "coordinator", "cfl-report", run_id]
                ),
            )
        ],
    )
    return {"ok": True}


@app.post("/api/stop")
def stop_all() -> dict:
    for name, proc in procs.items():
        if name != "coordinator":
            threading.Thread(target=proc.stop, daemon=True).start()
    return {"ok": True}


def _cleanup() -> None:
    for proc in procs.values():
        if proc.running:
            proc.popen.kill()


atexit.register(_cleanup)

if __name__ == "__main__":
    if any(s["state"] == "running" and s["service"] == "coordinator" for s in server_status()):
        follow_coordinator()
    url = f"http://127.0.0.1:{PORT}"
    print(f"demo panel: {url}")
    if "--no-browser" not in sys.argv:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
