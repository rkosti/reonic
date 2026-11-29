#!/usr/bin/env bash
set -euo pipefail

# Download persisted demo video, SRT, QA frames & visit data from Google Cloud Shell $HOME
export CLOUDSDK_METRICS_ENVIRONMENT="${CLOUDSDK_METRICS_ENVIRONMENT:+$CLOUDSDK_METRICS_ENVIRONMENT }datacloud.antigravity"

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$REPO_ROOT/data/demo_video"

echo "=== Checking Cloud Shell persistent output status ==="
gcloud cloud-shell ssh --command='echo "Status: $(cat "$HOME/reonic-persistent/output/status.txt" 2>/dev/null || echo UNKNOWN)"; ls -lh "$HOME/reonic-persistent/output"'

echo "=== Downloading rendered video, SRT & QA contact sheet ==="
gcloud cloud-shell scp "cloudshell:~/reonic-persistent/output/reonic_demo_2min.mp4" "localhost:$REPO_ROOT/reonic_demo_2min.mp4"
gcloud cloud-shell scp "cloudshell:~/reonic-persistent/output/reonic_demo_2min.srt" "localhost:$REPO_ROOT/reonic_demo_2min.srt"
gcloud cloud-shell scp "cloudshell:~/reonic-persistent/output/reonic_qa_frames.tar.gz" "localhost:/tmp/reonic_qa_frames.tar.gz"
tar -xzf /tmp/reonic_qa_frames.tar.gz -C "$REPO_ROOT/data/demo_video"
rm -f /tmp/reonic_qa_frames.tar.gz

echo "=== Downloaded locally ==="
ls -lh "$REPO_ROOT/reonic_demo_2min.mp4" "$REPO_ROOT/reonic_demo_2min.srt" "$REPO_ROOT/data/demo_video/qa_contact_sheet.jpg"
