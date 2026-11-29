#!/usr/bin/env bash
set -euo pipefail

# Launch the 1080x1920 PORTRAIT mobile UI demo video build in a PERSISTENT Google Cloud Shell session.
# Outputs persist permanently in BOTH:
#   1) Cloud Shell $HOME/reonic-persistent/output-mobile/
#   2) GCS gs://tomato-robot-poc-data-berlinhack26ber-4242/reonic-demo-mobile/
# Safe to close your Mac or this client immediately after step 3!
#
# Usage:
#   bash scripts/run_demo_in_cloud_shell.sh [--detach] [--provider gradium|gemini] [--subtitles]

export CLOUDSDK_METRICS_ENVIRONMENT="${CLOUDSDK_METRICS_ENVIRONMENT:+$CLOUDSDK_METRICS_ENVIRONMENT }datacloud.antigravity"

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUNDLE="/tmp/reonic_mobile_bundle.tar.gz"
DETACH=0
WORKER_ARGS=()

for arg in "$@"; do
  if [ "$arg" = "--detach" ]; then
    DETACH=1
  else
    WORKER_ARGS+=("$arg")
  fi
done

echo "=== 1/4 Packing mobile UI workspace bundle ==="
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
gcloud cloud-shell scp "localhost:$BUNDLE" "cloudshell:/tmp/reonic_mobile_bundle.tar.gz"

echo "=== 3/4 Launching persistent detached portrait build inside Cloud Shell (\$HOME/reonic-persistent/output-mobile) ==="
EXTRA_STR="${WORKER_ARGS[*]:-}"
gcloud cloud-shell ssh --authorize-session --command="set -e
rm -rf /tmp/reonic-mobile-demo
mkdir -p /tmp/reonic-mobile-demo \"\$HOME/reonic-persistent/output-mobile\"
tar -xzf /tmp/reonic_mobile_bundle.tar.gz -C /tmp/reonic-mobile-demo
chmod +x /tmp/reonic-mobile-demo/scripts/demo_video/cloud_shell_worker.sh
nohup setsid bash /tmp/reonic-mobile-demo/scripts/demo_video/cloud_shell_worker.sh ${EXTRA_STR} > \"\$HOME/reonic-persistent/output-mobile/build.log\" 2>&1 < /dev/null &
echo \"Detached PID=\$! — safe to close Mac/client. Log: \$HOME/reonic-persistent/output-mobile/build.log\""

rm -f "$BUNDLE"

if [ "$DETACH" -eq 1 ]; then
  echo "=== Running in detached persistent Cloud Shell mode ==="
  echo "Recover anytime later with: bash scripts/download_from_cloud_shell.sh"
  echo "Or from GCS: gcloud storage cp gs://tomato-robot-poc-data-berlinhack26ber-4242/reonic-demo-mobile/reonic_demo_mobile_portrait.mp4 ."
  exit 0
fi

echo "=== 4/4 Waiting for Cloud Shell build to finish (safe to Ctrl-C / close Mac — job keeps running!) ==="
while true; do
  RAW_STATUS="$(gcloud cloud-shell ssh --command='cat "$HOME/reonic-persistent/output-mobile/status.txt" 2>/dev/null || echo STARTING' 2>/dev/null | tr -d '\r' || echo RUNNING)"
  STATUS="$(printf '%s\n' "$RAW_STATUS" | grep -oE 'DONE|RUNNING|STARTING|FAILED[^[:cntrl:]]*' | tail -n 1 || echo RUNNING)"
  echo "[$(date +%H:%M:%S)] Cloud Shell mobile portrait status: $STATUS"
  if [ "$STATUS" = "DONE" ]; then
    break
  elif [[ "$STATUS" == FAILED* ]]; then
    gcloud cloud-shell ssh --command='tail -n 60 "$HOME/reonic-persistent/output-mobile/build.log"'
    exit 1
  fi
  sleep 12
done

bash "$REPO_ROOT/scripts/download_from_cloud_shell.sh"
