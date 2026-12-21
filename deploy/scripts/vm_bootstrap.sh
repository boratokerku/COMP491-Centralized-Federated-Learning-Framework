#!/usr/bin/env bash
# Install Docker Engine + Compose v2 (plus git and curl) on one or more Ubuntu VMs.
# Works for both `root@<ip>` (e.g. DigitalOcean) and non-root `ubuntu@<ip>` (Azure/GCP/AWS).
#
# Usage (from your Mac):
#   deploy/scripts/vm_bootstrap.sh root@203.0.113.7 root@203.0.113.8 root@203.0.113.9
#
# Or run directly on a VM:
#   deploy/scripts/vm_bootstrap.sh --local
set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  deploy/scripts/vm_bootstrap.sh [-i <ssh-key>] <user@host> [<user@host> ...]
  deploy/scripts/vm_bootstrap.sh --local

Installs Docker Engine, Docker Compose v2, git and curl on Ubuntu 22.04/24.04 VMs.
EOF
}

if [[ $# -eq 0 || "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

SSH_KEY="${CFL_SSH_KEY:-}"
TARGETS=()
LOCAL_MODE=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    -i|--ssh-key) SSH_KEY="$2"; shift 2 ;;
    --local) LOCAL_MODE=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) TARGETS+=("$1"); shift ;;
  esac
done

SSH_OPTS=(-o StrictHostKeyChecking=accept-new)
if [[ -n "$SSH_KEY" ]]; then
  SSH_OPTS+=(-i "$SSH_KEY")
fi

BOOTSTRAP_CMD='
set -euo pipefail
SUDO=""
if [ "$(id -u)" -ne 0 ]; then
  SUDO="sudo"
fi

export DEBIAN_FRONTEND=noninteractive
$SUDO apt-get update -qq
$SUDO apt-get install -y -qq ca-certificates curl git

if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | $SUDO sh
fi

$SUDO systemctl enable --now docker >/dev/null 2>&1 || true

if [ "$(id -u)" -ne 0 ]; then
  $SUDO usermod -aG docker "$USER" || true
fi

echo "OK on $(hostname) ($(hostname -I | awk "{print \$1}")): $($SUDO docker --version) | $($SUDO docker compose version)"
'

if [[ "$LOCAL_MODE" == "true" ]]; then
  bash -c "$BOOTSTRAP_CMD"
  exit 0
fi

for target in "${TARGETS[@]}"; do
  echo "==> Bootstrapping $target ..."
  ssh "${SSH_OPTS[@]}" "$target" "bash -s" <<< "$BOOTSTRAP_CMD"
done

echo ""
echo "All VMs bootstrapped. Note: for non-root users, a new SSH session picks up the docker group."
