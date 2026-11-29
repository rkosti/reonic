#!/usr/bin/env bash
set -euo pipefail

# Launch the 2-minute 1080p demo video build in a PERSISTENT Google Cloud Shell session.
# Outputs persist permanently in Cloud Shell's $HOME/reonic-persistent/output/
# (plus GCS backup) so you can safely close your Mac and download later anytime!
#
# Usage:
#   bash scripts/run_demo_in_cloud_shell.sh [--detach] [--provider gradium|gemini]

export CLOUDSDK_METRICS_ENVIRONMENT="${CLOUDSDK_METRICS_ENVIRONMENT:+$CLOUDSDK_METRICS_ENVIRONMENT }datacloud.antigravity"

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUNDLE="/tmp/reonic_cloud_bundle.tar.gz"
DETACH=0
WORKER_ARGS=()

for arg in "$@"; do
  if [ "$arg" = "--detach" ]; then
    DETACH=1
  else
    WORKER_ARGS+=("$arg")
  fi
done

echo "=== 1/4 Packing workspace bundle ==="
rm -f "$BUNDLE"
tar -czf "$BUNDLE" \
  -C "$REPO_ROOT" \
  --exclude='__pycache__' \
  --exclude='.DS_Store' \
  --exclude='data/uploads' \
  --exclude='data/demo_video' \
  --exclude='data/visits' \
  app \
  checklist \
  data/cache \
  data/dataset \
  data/generated_images \
  data/results.json \
  data/demo_voice_note.wav \
  data_reonic_big_hack \
  Images \
  scripts \
  tests \
  pyproject.toml \
  .env

ls -lh "$BUNDLE"

echo "=== 2/4 Uploading bundle to Cloud Shell ==="
gcloud cloud-shell scp "localhost:$BUNDLE" "cloudshell:/tmp/reonic_cloud_bundle.tar.gz"

echo "=== 3/4 Launching persistent detached build inside Cloud Shell (\$HOME/reonic-persistent/output) ==="
EXTRA_STR="${WORKER_ARGS[*]:-}"
gcloud cloud-shell ssh --authorize-session --command="set -e
mkdir -p /tmp/reonic-demo \"\$HOME/reonic-persistent/output\"
tar -xzf /tmp/reonic_cloud_bundle.tar.gz -C /tmp/reonic-demo
chmod +x /tmp/reonic-demo/scripts/demo_video/cloud_shell_worker.sh
nohup setsid bash /tmp/reonic-demo/scripts/demo_video/cloud_shell_worker.sh ${EXTRA_STR} > \"\$HOME/reonic-persistent/output/build.log\" 2>&1 < /dev/null &
echo \"Detached PID=\$! — safe to close Mac. Log: \$HOME/reonic-persistent/output/build.log\""

rm -f "$BUNDLE"

if [ "$DETACH" -eq 1 ]; then
  echo "=== Running in detached persistent Cloud Shell mode ==="
  echo "Download anytime later with: bash scripts/download_from_cloud_shell.sh"
  exit 0
fi

echo "=== 4/4 Waiting for Cloud Shell build to finish (safe to Ctrl-C / close Mac — job keeps running!) ==="
while true; do
  RAW_STATUS="$(gcloud cloud-shell ssh --command='cat "$HOME/reonic-persistent/output/status.txt" 2>/dev/null || echo STARTING' 2>/dev/null | tr -d '\r' || echo RUNNING)"
  STATUS="$(printf '%s\n' "$RAW_STATUS" | grep -oE 'DONE|RUNNING|STARTING|FAILED[^[:cntrl:]]*' | tail -n 1 || echo RUNNING)"
  echo "[$(date +%H:%M:%S)] Cloud Shell status: $STATUS"
  if [ "$STATUS" = "DONE" ]; then
    break
  elif [[ "$STATUS" == FAILED* ]]; then
    gcloud cloud-shell ssh --command='tail -n 60 "$HOME/reonic-persistent/output/build.log"'
    exit 1
  fi
  sleep 12
done

bash "$REPO_ROOT/scripts/download_from_cloud_shell.sh"
