#!/usr/bin/env bash
# Provision and start the CFL server stack on a cloud VM from your local repository checkout.
#
# What this script does:
#   1. Clones (or updates) the repository in ~/cfl on the server VM.
#   2. Copies ONLY the held-out test.csv files (never any client_i partition!) to the server VM.
#   3. Creates ~/cfl/deploy/.env with sslip.io domains and strong random passwords (if missing).
#   4. Starts postgres, migrate, coordinator, gateway, web, grafana and caddy (--profile web).
#   5. Verifies https://fl.<ip>.sslip.io/health.
#
# Usage (from repository root):
#   CFL_WEB_USERS='admin:$2b$12$...' deploy/scripts/vm_deploy_server.sh root@203.0.113.7
#   CFL_WEB_USERS='admin:$2b$12$...' deploy/scripts/vm_deploy_server.sh ubuntu@203.0.113.7 \
#     --web-domain centralizedfl.com --gateway-domain fl.centralizedfl.com \
#     --www-domain www.centralizedfl.com --server-image ghcr.io/boratokerku/cfl-server:0.2.0
#
# Options:
#   -i, --ssh-key <path>     SSH private key file (or set CFL_SSH_KEY)
#   --public-ip <ip>         Public IPv4 if different from the SSH host (default: host part of target)
#   --web-domain <host>      Custom domain for website & Grafana (default: <dashed-ip>.sslip.io)
#   --gateway-domain <host>  Custom domain for client gateway (default: fl.<dashed-ip>.sslip.io)
#   --www-domain <host>      Optional www domain redirected to --web-domain (e.g. www.centralizedfl.com)
#   --server-image <ref>     Prebuilt server image (e.g. ghcr.io/boratokerku/cfl-server:0.2.0)
#                            If omitted, Docker builds backend/ on the server VM.
#   --branch <name>          Git branch to checkout on the server VM (default: main)
#   --force-env              Overwrite existing ~/cfl/deploy/.env on the server VM
set -euo pipefail

REPO_URL="${CFL_REPO_URL:-https://github.com/boratokerku/COMP491-Centralized-Federated-Learning-Framework.git}"
REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

usage() {
  sed -n '2,26p' "$0" | sed 's/^# \{0,1\}//'
}

if [[ $# -eq 0 || "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

TARGET="$1"
shift

PUBLIC_IP="${TARGET#*@}"
SSH_KEY="${CFL_SSH_KEY:-}"
WEB_DOMAIN=""
GATEWAY_DOMAIN=""
WWW_DOMAIN=""
SERVER_IMAGE=""
BRANCH="main"
FORCE_ENV=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    -i|--ssh-key) SSH_KEY="$2"; shift 2 ;;
    --public-ip) PUBLIC_IP="$2"; shift 2 ;;
    --web-domain) WEB_DOMAIN="$2"; shift 2 ;;
    --gateway-domain) GATEWAY_DOMAIN="$2"; shift 2 ;;
    --www-domain) WWW_DOMAIN="$2"; shift 2 ;;
    --server-image) SERVER_IMAGE="$2"; shift 2 ;;
    --branch) BRANCH="$2"; shift 2 ;;
    --force-env) FORCE_ENV=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 1 ;;
  esac
done

SSH_OPTS=(-o StrictHostKeyChecking=accept-new)
if [[ -n "$SSH_KEY" ]]; then
  SSH_OPTS+=(-i "$SSH_KEY")
fi

TABULAR_TEST="$REPO_ROOT/data/tabular/partitions/bank_marketing/test.csv"
TEXT_TEST="$REPO_ROOT/data/text/partitions/sms_spam/test.csv"

if [[ ! -f "$TABULAR_TEST" && ! -f "$TEXT_TEST" ]]; then
  echo "Error: neither tabular nor text held-out test.csv found under $REPO_ROOT/data/." >&2
  echo "Run backend/scripts/partition_tabular.py and/or partition_text.py first." >&2
  exit 1
fi

DASHED_IP="${PUBLIC_IP//./-}"
GATEWAY_DOMAIN="${GATEWAY_DOMAIN:-fl.${DASHED_IP}.sslip.io}"
WEB_DOMAIN="${WEB_DOMAIN:-${DASHED_IP}.sslip.io}"

echo "==> Target VM:       $TARGET"
echo "==> Gateway domain:  https://$GATEWAY_DOMAIN"
echo "==> Web & Grafana:   https://$WEB_DOMAIN"
if [[ -n "$WWW_DOMAIN" ]]; then
  echo "==> WWW redirect:    https://$WWW_DOMAIN -> https://$WEB_DOMAIN"
fi
if [[ -n "$SERVER_IMAGE" ]]; then
  echo "==> Server image:    $SERVER_IMAGE (pull)"
else
  echo "==> Server image:    build on VM"
fi

echo ""
echo "==> [1/5] Syncing repository into ~/cfl on $TARGET ..."
ssh "${SSH_OPTS[@]}" "$TARGET" bash -s -- "$REPO_URL" "$BRANCH" <<'EOF'
set -euo pipefail
REPO_URL="$1"
BRANCH="$2"
if [ -d "$HOME/cfl/.git" ]; then
  git -C "$HOME/cfl" fetch --all --prune
  git -C "$HOME/cfl" checkout "$BRANCH"
  git -C "$HOME/cfl" pull --ff-only origin "$BRANCH"
else
  git clone --branch "$BRANCH" "$REPO_URL" "$HOME/cfl"
fi
mkdir -p "$HOME/cfl/data/tabular/partitions/bank_marketing" \
         "$HOME/cfl/data/text/partitions/sms_spam"
EOF

echo "==> [2/5] Copying ONLY held-out test.csv files (no client partitions) ..."
if [[ -f "$TABULAR_TEST" ]]; then
  scp "${SSH_OPTS[@]}" -q "$TABULAR_TEST" "$TARGET:cfl/data/tabular/partitions/bank_marketing/test.csv"
  echo "    copied bank_marketing/test.csv"
fi
if [[ -f "$TEXT_TEST" ]]; then
  scp "${SSH_OPTS[@]}" -q "$TEXT_TEST" "$TARGET:cfl/data/text/partitions/sms_spam/test.csv"
  echo "    copied sms_spam/test.csv"
fi

echo "==> [3/5] Configuring ~/cfl/deploy/.env ..."
REMOTE_HAS_ENV="$(ssh "${SSH_OPTS[@]}" "$TARGET" '[ -f "$HOME/cfl/deploy/.env" ] && echo yes || echo no')"

if [[ "$REMOTE_HAS_ENV" == "yes" && "$FORCE_ENV" == "false" ]]; then
  echo "    ~/cfl/deploy/.env already exists (pass --force-env to regenerate)."
else
  rand_pw() { openssl rand -hex 16; }
  PG_PW="$(rand_pw)"
  WEB_DB_PW="$(rand_pw)"
  GRAFANA_PW="$(rand_pw)"
  SESSION_SECRET="$(openssl rand -hex 32)"
  WEB_USERS="${CFL_WEB_USERS:-}"

  if [[ -z "$WEB_USERS" ]]; then
    echo "    Note: CFL_WEB_USERS env var is not set; internal login (/app/* and /grafana/) will"
    echo "    stay disabled until you add CFL_WEB_USERS='admin:<bcrypt-hash>' to ~/cfl/deploy/.env."
  fi

  ssh "${SSH_OPTS[@]}" "$TARGET" 'umask 077 && cat > "$HOME/cfl/deploy/.env"' <<EOF
# Generated by deploy/scripts/vm_deploy_server.sh
POSTGRES_USER=cfl
POSTGRES_PASSWORD=${PG_PW}
POSTGRES_DB=cfl
CFL_WEB_DB_PASSWORD=${WEB_DB_PW}
GRAFANA_ADMIN_PASSWORD=${GRAFANA_PW}
CFL_WEB_SESSION_SECRET=${SESSION_SECRET}
CFL_WEB_USERS='${WEB_USERS}'

CFL_GATEWAY_DOMAIN=${GATEWAY_DOMAIN}
CFL_WEB_DOMAIN=${WEB_DOMAIN}
CFL_WEB_WWW_DOMAIN=${WWW_DOMAIN}
CFL_HTTP_PORT=80
CFL_HTTPS_PORT=443
CFL_POSTGRES_PORT=5432

CFL_ALLOWED_CLIENT_VERSIONS=
CFL_CADDYFILE=./Caddyfile
CFL_REQUIRE_MTLS=false
CFL_VERSION=dev
CFL_SERVER_DATA=../data
${SERVER_IMAGE:+CFL_SERVER_IMAGE=${SERVER_IMAGE}}
EOF
  echo "    wrote ~/cfl/deploy/.env (mode 600)"
fi

echo "==> [4/5] Starting server stack (--profile web) ..."
ssh "${SSH_OPTS[@]}" "$TARGET" bash -s -- "$SERVER_IMAGE" <<'EOF'
set -euo pipefail
SERVER_IMAGE="$1"
DOCKER="docker"
if ! docker info >/dev/null 2>&1; then
  DOCKER="sudo docker"
fi
cd "$HOME/cfl"
if [ -n "$SERVER_IMAGE" ]; then
  $DOCKER pull "$SERVER_IMAGE"
  $DOCKER compose -f deploy/docker-compose.yml --profile web build web
  $DOCKER compose -f deploy/docker-compose.yml --profile web up -d --no-build
else
  $DOCKER compose -f deploy/docker-compose.yml --profile web up -d --build
fi
$DOCKER compose -f deploy/docker-compose.yml --profile web ps
EOF

echo "==> [5/5] Waiting for HTTPS health check at https://$GATEWAY_DOMAIN/health ..."
for attempt in $(seq 1 24); do
  if curl -fsS --max-time 5 "https://${GATEWAY_DOMAIN}/health" >/dev/null 2>&1; then
    echo ""
    echo "Server is live!"
    echo "  Gateway: https://${GATEWAY_DOMAIN}/health"
    echo "  Website: https://${WEB_DOMAIN}"
    echo ""
    echo "Next: register your client VMs on the server:"
    echo "  ssh ${TARGET} 'cd ~/cfl && docker compose -f deploy/docker-compose.yml run --rm gateway cfl-admin add-client vm-bank-0'"
    echo "  ssh ${TARGET} 'cd ~/cfl && docker compose -f deploy/docker-compose.yml run --rm gateway cfl-admin add-client vm-bank-1'"
    echo "  ssh ${TARGET} 'cd ~/cfl && docker compose -f deploy/docker-compose.yml run --rm gateway cfl-admin add-client vm-bank-2'"
    exit 0
  fi
  sleep 5
done

echo ""
echo "Warning: https://${GATEWAY_DOMAIN}/health did not answer within 120s." >&2
echo "Check Caddy and gateway logs on the server:" >&2
echo "  ssh ${TARGET} 'cd ~/cfl && docker compose -f deploy/docker-compose.yml logs --tail 50 caddy gateway'" >&2
exit 1
