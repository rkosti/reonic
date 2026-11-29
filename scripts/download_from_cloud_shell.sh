#!/usr/bin/env bash
set -euo pipefail

# Recover persisted 1080x1920 PORTRAIT mobile UI demo video, SRT & QA frames
# Primary source: Google Cloud Shell $HOME/reonic-persistent/output-mobile/
# Fallback source: gs://tomato-robot-poc-data-berlinhack26ber-4242/reonic-demo-mobile/
export CLOUDSDK_METRICS_ENVIRONMENT="${CLOUDSDK_METRICS_ENVIRONMENT:+$CLOUDSDK_METRICS_ENVIRONMENT }datacloud.antigravity"

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
GCS_SRC="gs://tomato-robot-poc-data-berlinhack26ber-4242/reonic-demo-mobile"
mkdir -p "$REPO_ROOT/data/demo_video"

echo "=== Checking Cloud Shell persistent output-mobile status ==="
if gcloud cloud-shell ssh --command='echo "Status: $(cat "$HOME/reonic-persistent/output-mobile/status.txt" 2>/dev/null || echo UNKNOWN)"; ls -lh "$HOME/reonic-persistent/output-mobile"'; then
  echo "=== Downloading portrait video, SRT & QA frames from Cloud Shell \$HOME ==="
  gcloud cloud-shell scp "cloudshell:~/reonic-persistent/output-mobile/reonic_demo_mobile_portrait.mp4" "localhost:$REPO_ROOT/reonic_demo_mobile_portrait.mp4"
  gcloud cloud-shell scp "cloudshell:~/reonic-persistent/output-mobile/reonic_demo_mobile_portrait.srt" "localhost:$REPO_ROOT/reonic_demo_mobile_portrait.srt"
  gcloud cloud-shell scp "cloudshell:~/reonic-persistent/output-mobile/reonic_qa_frames.tar.gz" "localhost:/tmp/reonic_qa_frames_mobile.tar.gz"
  tar -xzf /tmp/reonic_qa_frames_mobile.tar.gz -C "$REPO_ROOT/data/demo_video"
  rm -f /tmp/reonic_qa_frames_mobile.tar.gz
else
  echo "=== Falling back to GCS mirror ($GCS_SRC) ==="
  gcloud storage cp "$GCS_SRC/reonic_demo_mobile_portrait.mp4" "$REPO_ROOT/reonic_demo_mobile_portrait.mp4"
  gcloud storage cp "$GCS_SRC/reonic_demo_mobile_portrait.srt" "$REPO_ROOT/reonic_demo_mobile_portrait.srt"
  gcloud storage cp "$GCS_SRC/qa_contact_sheet.jpg" "$REPO_ROOT/data/demo_video/qa_contact_sheet.jpg"
fi

echo "=== Downloaded locally ==="
ls -lh "$REPO_ROOT/reonic_demo_mobile_portrait.mp4" "$REPO_ROOT/reonic_demo_mobile_portrait.srt" "$REPO_ROOT/data/demo_video/qa_contact_sheet.jpg"
