#!/usr/bin/env bash
# One-time setup of CodePair on a fresh Ubuntu 24.04 server.
#
#   sudo bash deploy/setup.sh codepair.example.com    # with a domain: automatic HTTPS
#   sudo bash deploy/setup.sh                         # no domain yet: plain http://<server-ip>
#
# Safe to run again (it updates the code and keeps the database and secret).
set -euo pipefail

DOMAIN="${1:-}"
APP=/opt/codepair
DATA=/var/lib/codepair
ENVF=/etc/codepair.env
SRC="$(cd "$(dirname "$0")/.." && pwd)"

[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }
. /etc/os-release
[ "${ID:-}" = ubuntu ] || echo "warning: tested on Ubuntu 24.04, this is ${PRETTY_NAME:-unknown}"

echo "==> installing packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -y -q python3 python3-venv gcc g++ libc6-dev util-linux sqlite3 curl rsync debian-keyring debian-archive-keyring apt-transport-https ufw
if ! command -v caddy >/dev/null; then
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -q && apt-get install -y -q caddy
fi

echo "==> copying the app to $APP"
mkdir -p "$APP" "$DATA" /var/backups/codepair
if [ "$SRC" != "$APP" ]; then
  rsync -a --delete --exclude data --exclude '*.db*' --exclude secret.key --exclude .git --exclude node_modules --exclude venv "$SRC"/ "$APP"/
fi
python3 -m venv "$APP/venv"
"$APP/venv/bin/pip" install -q --upgrade pip
"$APP/venv/bin/pip" install -q -r "$APP/requirements.txt"
chmod 700 "$DATA"

echo "==> settings in $ENVF"
if [ ! -f "$ENVF" ]; then
  umask 077
  cat > "$ENVF" <<EOF
CODEPAIR_ENV=production
CODEPAIR_SECRET=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
CODEPAIR_DB=$DATA/codepair.db
CODEPAIR_TRUST_PROXY=1
CODEPAIR_JUDGES=$(( $(nproc) > 1 ? $(nproc) : 1 ))
EOF
fi
chmod 600 "$ENVF"

echo "==> service"
cp "$APP/deploy/codepair.service" /etc/systemd/system/codepair.service
systemctl daemon-reload
systemctl enable --now codepair
systemctl restart codepair

echo "==> web server (Caddy)"
if [ -n "$DOMAIN" ]; then
  sed "s/{\$DOMAIN}/$DOMAIN/" "$APP/deploy/Caddyfile" > /etc/caddy/Caddyfile
else
  sed "s/{\$DOMAIN}/:80/" "$APP/deploy/Caddyfile" > /etc/caddy/Caddyfile
fi
systemctl enable caddy >/dev/null
systemctl reload caddy || systemctl restart caddy

echo "==> firewall: SSH, HTTP, HTTPS only"
ufw allow OpenSSH >/dev/null
ufw allow 80/tcp >/dev/null
ufw allow 443/tcp >/dev/null
ufw --force enable >/dev/null

echo "==> daily database backup at 03:15 (keeps 14 days)"
install -m 755 "$APP/deploy/backup.sh" /usr/local/bin/codepair-backup
echo "15 3 * * * root /usr/local/bin/codepair-backup" > /etc/cron.d/codepair-backup

echo "==> checking"
for i in $(seq 1 30); do
  curl -fsS http://127.0.0.1:8000/healthz >/dev/null 2>&1 && break
  sleep 1
done
curl -fsS http://127.0.0.1:8000/healthz && echo
if [ -n "$DOMAIN" ]; then
  echo "Done. Open https://$DOMAIN (the HTTPS certificate can take a minute the first time)."
else
  echo "Done. Open http://$(curl -fsS https://api.ipify.org 2>/dev/null || hostname -I | awk '{print $1}')"
fi
echo "Logs: journalctl -u codepair -f"
