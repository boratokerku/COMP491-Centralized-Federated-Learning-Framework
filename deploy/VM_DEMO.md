# Multi-VM Cloud Demo Runbook

Step-by-step commands to deploy the server and client sites on separate cloud VMs (DigitalOcean, Azure, GCP, AWS or Hetzner) and manage everything from your laptop over SSH.

## Topology

- **1 × Server VM** (`2 vCPU, 4 GB RAM, 20 GB disk`, Ubuntu 24.04 `x86_64`, Public IP, inbound ports `22`, `80`, `443/tcp`, `443/udp`): runs PostgreSQL, Coordinator, Gateway, Website, Grafana and Caddy (automatic Let's Encrypt TLS via `sslip.io`). Holds **only** the held-out `test.csv`.
- **3 × Client VMs** (`1–2 vCPU, 2 GB RAM, 15 GB disk`, Ubuntu 24.04 `x86_64`, inbound `22/tcp` only): each holds **only** its own `client_i` CSVs (`train.csv`, `val.csv`, `test.csv`) and runs `cfl-client`.

## 0. One-Time Local Prep (on your laptop)

1. Ensure you have an SSH public key (`~/.ssh/id_ed25519.pub`) added to your cloud provider.
2. Publish the `linux/amd64` Docker images to GHCR:
   ```bash
   git tag v0.1.0 && git push origin v0.1.0
   ```
   Wait for the GitHub Actions `images` workflow to finish, and make sure the `cfl-server` and `cfl-client` packages in GitHub Packages are **Public** (or `docker login ghcr.io` on the VMs).
3. Generate the internal website login hash (password must be at least 12 characters):
   ```bash
   node frontend/scripts/hash-password.mjs
   ```

## 1. Install Docker on All 4 VMs (one command from your laptop)

Replace `root@<IP>` with `ubuntu@<IP>` if using Azure/GCP/AWS:

```bash
deploy/scripts/vm_bootstrap.sh root@<SERVER_IP> root@<C0_IP> root@<C1_IP> root@<C2_IP>
```

## 2. Deploy the Server VM

```bash
export CFL_WEB_USERS='admin:<bcrypt-hash-from-step-0>'
deploy/scripts/vm_deploy_server.sh root@<SERVER_IP> --server-image ghcr.io/boratokerku/cfl-server:0.1.0
```

Register the 3 client VMs and save each printed token (shown once):

```bash
ssh root@<SERVER_IP> 'cd ~/cfl && docker compose -f deploy/docker-compose.yml run --rm gateway cfl-admin add-client vm-bank-0'
ssh root@<SERVER_IP> 'cd ~/cfl && docker compose -f deploy/docker-compose.yml run --rm gateway cfl-admin add-client vm-bank-1'
ssh root@<SERVER_IP> 'cd ~/cfl && docker compose -f deploy/docker-compose.yml run --rm gateway cfl-admin add-client vm-bank-2'
```

## 3. Deploy the 3 Client VMs

Replace `<DASHED_IP>` with `<SERVER_IP>` dots turned into dashes (e.g. `203.0.113.7` → `203-0-113-7`):

```bash
SERVER_URL="https://fl.<DASHED_IP>.sslip.io"
IMG="ghcr.io/boratokerku/cfl-client:0.1.0"

deploy/scripts/vm_deploy_client.sh root@<C0_IP> vm-bank-0 tabular data/tabular/partitions/bank_marketing/client_0 "$SERVER_URL" '<TOKEN_0>' "$IMG"
deploy/scripts/vm_deploy_client.sh root@<C1_IP> vm-bank-1 tabular data/tabular/partitions/bank_marketing/client_1 "$SERVER_URL" '<TOKEN_1>' "$IMG"
deploy/scripts/vm_deploy_client.sh root@<C2_IP> vm-bank-2 tabular data/tabular/partitions/bank_marketing/client_2 "$SERVER_URL" '<TOKEN_2>' "$IMG"
```

## 4. Start a Federated Training Run

Pick any distributed config under `backend/configs/demo_*.yaml` (e.g. `demo_tabular.yaml`, `demo_tabular_fedadam.yaml`, `demo_tabular_fednova.yaml`, `demo_tabular_fedmedian.yaml`, `demo_tabular_fedadam_privacy.yaml`):

```bash
ssh root@<SERVER_IP> 'cd ~/cfl && docker compose -f deploy/docker-compose.yml run --rm coordinator \
  python -m cfl.coordinator --models /models --start configs/demo_tabular.yaml --no-serve'
```

Open `https://<DASHED_IP>.sslip.io` in your browser (`/app/rounds`, `/app/clients`, `/app/dashboards`, `/app/reports`).

## 5. Live Demo Checklist (5 Minutes)

1. **Data isolation:** On each client VM show `hostname -I && ls ~/cfl-client/data/` (different IPs, only its own split); on the server VM show `ls ~/cfl/data/tabular/partitions/bank_marketing/` (only `test.csv`).
2. **Real HTTPS + monitoring:** Open `https://<DASHED_IP>.sslip.io/app/rounds` and `/app/dashboards` (Grafana).
3. **Live dropout & recovery:**
   ```bash
   ssh root@<C2_IP> 'cd ~/cfl-client && docker compose --env-file client.env stop client'
   # Wait one round to show quorum continues with 2 clients, then bring it back:
   ssh root@<C2_IP> 'cd ~/cfl-client && docker compose --env-file client.env start client'
   ```
4. **Coordinator crash-resume:**
   ```bash
   ssh root@<SERVER_IP> 'cd ~/cfl && docker compose -f deploy/docker-compose.yml restart coordinator'
   ```
5. **Final model verification:** After completion, verify the downloaded final model on a client VM:
   ```bash
   ssh root@<C0_IP> 'cd ~/cfl-client && docker compose --env-file client.env exec client ls -la /state/final/'
   ```

## 6. Cleanup

Destroy (delete) all 4 VMs in your cloud dashboard after the demo so disk/IP charges stop completely.
