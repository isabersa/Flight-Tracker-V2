#!/bin/sh

set -eu

BASE_URL="http://127.0.0.1:8000"

# Wait until the local backend is responding.
until curl -fsS --max-time 3 \
    "$BASE_URL/api/status" >/dev/null 2>&1
do
    sleep 2
done

# Allow the desktop to finish initializing.
sleep 3

# Launch the dedicated flight tracker browser.
exec flock -n "$XDG_RUNTIME_DIR/flight-tracker-kiosk.lock" \
    chromium \
    --ozone-platform=wayland \
    --kiosk \
    --password-store=basic \
    --no-first-run \
    --noerrdialogs \
    --user-data-dir="$HOME/.local/share/flight-tracker/chromium" \
    "$BASE_URL/"