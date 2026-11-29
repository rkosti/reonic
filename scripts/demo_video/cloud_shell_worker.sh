#!/usr/bin/env bash
set -euo pipefail

# Persistent Cloud Shell worker:
# - Heavy disposable caches (venv + Chromium) stay in /tmp (preserves 5 GB $HOME quota)
# - All rendered artifacts & logs persist permanently in $HOME/reonic-persistent/output/
#   so closing your Mac NEVER loses your video or data!

PERSIST_OUT="$HOME/reonic-persistent/output"
WORK="/tmp/reonic-demo"
VENV="/tmp/reonic-venv"
export PLAYWRIGHT_BROWSERS_PATH="/tmp/pw-browsers"
export DEBIAN_FRONTEND=noninteractive
export PYTHONUNBUFFERED=1

mkdir -p "$PERSIST_OUT" "$HOME/.cloudshell"
touch "$HOME/.cloudshell/no-apt-get-warning"
echo "RUNNING" > "$PERSIST_OUT/status.txt"

cleanup() {
  local rc=$?
  rm -f "$WORK/.env" /tmp/reonic_cloud_bundle.tar.gz
  if [ "$rc" -ne 0 ]; then
    echo "FAILED (exit $rc)" > "$PERSIST_OUT/status.txt"
  fi
}
trap cleanup EXIT

echo "=== [CloudShell 1/5] Preparing workspace at $WORK (persistent output: $PERSIST_OUT) ==="
chmod 600 "$WORK/.env"
mkdir -p "$WORK/data/visits" "$WORK/data/uploads" "$WORK/data/custom_checklists"
df -h /tmp "$HOME"

echo "=== [CloudShell 2/5] Checking FFmpeg & fonts ==="
if ! command -v ffmpeg >/dev/null 2>&1 || [ ! -f /usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf ]; then
  sudo apt-get update -qq </dev/null
  sudo apt-get install -y -qq ffmpeg fonts-dejavu-core </dev/null
fi
ffmpeg -version | head -n 1

echo "=== [CloudShell 3/5] Setting up Python venv & Playwright Chromium ==="
if [ ! -x "$VENV/bin/python" ]; then
  python3 -m venv "$VENV"
  "$VENV/bin/pip" install -q --upgrade pip
fi

"$VENV/bin/pip" install -q \
  fastapi "uvicorn[standard]" python-multipart pydantic python-dotenv httpx pillow \
  google-genai gradium websockets vonage vonage-messages \
  opentelemetry-sdk opentelemetry-exporter-otlp-proto-http opentelemetry-instrumentation-fastapi \
  playwright pytest pytest-asyncio

if [ ! -d "$PLAYWRIGHT_BROWSERS_PATH" ] || [ -z "$(ls -A "$PLAYWRIGHT_BROWSERS_PATH" 2>/dev/null || true)" ]; then
  "$VENV/bin/playwright" install chromium </dev/null
  sudo "$VENV/bin/playwright" install-deps chromium </dev/null >/dev/null 2>&1 || sudo "$VENV/bin/playwright" install-deps chromium </dev/null
fi

echo "=== [CloudShell 4/5] Running pytest verification ==="
cd "$WORK"
"$VENV/bin/pytest" tests/ -v

echo "=== [CloudShell 5/5] Building 2-min demo video (Gradium TTS + Playwright + FFmpeg) ==="
"$VENV/bin/python" scripts/build_demo_video.py --provider gradium "$@"

echo "=== [Persist] Saving final video, SRT, QA frames & visit state to $PERSIST_OUT ==="
cp -f "$WORK/reonic_demo_2min.mp4" "$PERSIST_OUT/reonic_demo_2min.mp4"
cp -f "$WORK/reonic_demo_2min.srt" "$PERSIST_OUT/reonic_demo_2min.srt"
cp -f "$WORK/data/demo_video/qa_contact_sheet.jpg" "$PERSIST_OUT/qa_contact_sheet.jpg"
tar -czf "$PERSIST_OUT/reonic_qa_frames.tar.gz" -C "$WORK/data/demo_video" qa_contact_sheet.jpg qa_frames manifest.json clips_manifest.json
tar -czf "$PERSIST_OUT/reonic_visits_data.tar.gz" -C "$WORK/data" visits cache

# Optional bonus backup to GCS bucket (fail-open if IAM disallows writes)
if command -v gcloud >/dev/null 2>&1; then
  CLOUDSDK_METRICS_ENVIRONMENT="datacloud.cloud-shell" gcloud storage cp \
    "$PERSIST_OUT/reonic_demo_2min.mp4" \
    "$PERSIST_OUT/reonic_demo_2min.srt" \
    "$PERSIST_OUT/qa_contact_sheet.jpg" \
    "gs://tomato-robot-poc-data-berlinhack26ber-4242/reonic-demo-output/" 2>/dev/null \
    && echo "[Persist] Mirrored outputs to gs://tomato-robot-poc-data-berlinhack26ber-4242/reonic-demo-output/" \
    || echo "[Persist] Saved safely in Cloud Shell persistent \$HOME ($PERSIST_OUT)"
fi

echo "DONE" > "$PERSIST_OUT/status.txt"
ls -lh "$PERSIST_OUT"
