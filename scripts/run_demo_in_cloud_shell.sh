#!/usr/bin/env bash
set -euo pipefail

# Build the 2-minute 1080p demo video inside Google Cloud Shell (/tmp/reonic-demo)
# Zero Homebrew / Playwright / FFmpeg installs on the local Mac.
# Usage: bash scripts/run_demo_in_cloud_shell.sh [--provider gradium|gemini] [--voice-id ...]

export CLOUDSDK_METRICS_ENVIRONMENT="${CLOUDSDK_METRICS_ENVIRONMENT:+$CLOUDSDK_METRICS_ENVIRONMENT }datacloud.antigravity"

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUNDLE="/tmp/reonic_cloud_bundle.tar.gz"
EXTRA_ARGS="$*"

echo "=== 1/4 Packing minimal workspace bundle (~45 MB) ==="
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
  data/diagrams \
  data/generated_images \
  data/results.json \
  data/demo_voice_note.wav \
  data_reonic_big_hack \
  Images \
  scripts \
  pyproject.toml \
  .env

ls -lh "$BUNDLE"

echo "=== 2/4 Uploading bundle to Cloud Shell (/tmp) ==="
gcloud cloud-shell scp "localhost:$BUNDLE" "cloudshell:/tmp/reonic_cloud_bundle.tar.gz"

echo "=== 3/4 Running Playwright + Gradium TTS + FFmpeg build in Cloud Shell ==="
gcloud cloud-shell ssh --authorize-session --command="bash -s" <<REMOTE_EOF
set -euo pipefail
WORK=/tmp/reonic-demo
export PLAYWRIGHT_BROWSERS_PATH=/tmp/pw-browsers

trap 'rm -f "\$WORK/.env" /tmp/reonic_cloud_bundle.tar.gz' EXIT

mkdir -p "\$WORK"
tar -xzf /tmp/reonic_cloud_bundle.tar.gz -C "\$WORK"
chmod 600 "\$WORK/.env"
mkdir -p "\$WORK/data/visits" "\$WORK/data/uploads" "\$WORK/data/custom_checklists"

# Ensure ffmpeg + fonts are available
if ! command -v ffmpeg >/dev/null 2>&1; then
  sudo apt-get update -qq
  sudo apt-get install -y -qq ffmpeg fonts-dejavu-core
elif [ ! -f /usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf ]; then
  sudo apt-get update -qq && sudo apt-get install -y -qq fonts-dejavu-core
fi

# Setup isolated venv inside /tmp (avoids 5 GB \$HOME quota)
if [ ! -x "\$WORK/.venv/bin/python" ]; then
  python3 -m venv "\$WORK/.venv"
  "\$WORK/.venv/bin/pip" install -q --upgrade pip
fi

"\$WORK/.venv/bin/pip" install -q \
  fastapi "uvicorn[standard]" python-multipart pydantic python-dotenv httpx pillow \
  google-genai gradium websockets vonage vonage-messages \
  opentelemetry-sdk opentelemetry-exporter-otlp-proto-http opentelemetry-instrumentation-fastapi \
  playwright

# Install Chromium + Linux system libraries once into /tmp/pw-browsers
if [ ! -d "\$PLAYWRIGHT_BROWSERS_PATH" ] || [ -z "\$(ls -A "\$PLAYWRIGHT_BROWSERS_PATH" 2>/dev/null || true)" ]; then
  "\$WORK/.venv/bin/playwright" install chromium
  sudo "\$WORK/.venv/bin/playwright" install-deps chromium
fi

cd "\$WORK"
"\$WORK/.venv/bin/python" scripts/build_demo_video.py --provider gradium ${EXTRA_ARGS}

# Package QA frames for easy download
tar -czf /tmp/reonic_qa_frames.tar.gz -C "\$WORK/data/demo_video" qa_contact_sheet.jpg qa_frames manifest.json
ls -lh "\$WORK/reonic_demo_2min.mp4" "\$WORK/reonic_demo_2min.srt" /tmp/reonic_qa_frames.tar.gz
REMOTE_EOF

echo "=== 4/4 Downloading rendered video, SRT & QA frames back locally ==="
mkdir -p "$REPO_ROOT/data/demo_video"
gcloud cloud-shell scp "cloudshell:/tmp/reonic-demo/reonic_demo_2min.mp4" "localhost:$REPO_ROOT/reonic_demo_2min.mp4"
gcloud cloud-shell scp "cloudshell:/tmp/reonic-demo/reonic_demo_2min.srt" "localhost:$REPO_ROOT/reonic_demo_2min.srt"
gcloud cloud-shell scp "cloudshell:/tmp/reonic_qa_frames.tar.gz" "localhost:/tmp/reonic_qa_frames.tar.gz"
tar -xzf /tmp/reonic_qa_frames.tar.gz -C "$REPO_ROOT/data/demo_video"
rm -f "$BUNDLE" /tmp/reonic_qa_frames.tar.gz

echo "=== DONE ==="
ls -lh "$REPO_ROOT/reonic_demo_2min.mp4" "$REPO_ROOT/reonic_demo_2min.srt" "$REPO_ROOT/data/demo_video/qa_contact_sheet.jpg"
