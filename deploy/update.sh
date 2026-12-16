#!/usr/bin/env bash
# Pull the latest code from GitHub and restart. Run on the server:
#   cd ~/codepair && git pull && sudo bash deploy/update.sh
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }
SRC="$(cd "$(dirname "$0")/.." && pwd)"
/usr/local/bin/codepair-backup || true
rsync -a --delete --exclude data --exclude '*.db*' --exclude secret.key --exclude .git --exclude node_modules --exclude venv "$SRC"/ /opt/codepair/
/opt/codepair/venv/bin/pip install -q -r /opt/codepair/requirements.txt
systemctl restart codepair
sleep 2 && curl -fsS http://127.0.0.1:8000/healthz && echo " updated"
