#!/bin/bash
set -euo pipefail
umask 077

mode=${1:?}
shift
# Not xvfb-run: it would take the stop signal and leave Chromium no time to save cookies.
mkfifo /tmp/display
Xvfb -displayfd 3 -screen 0 1280x900x24 -nolisten tcp 3>/tmp/display 2>/tmp/xvfb.log &
read -r display < /tmp/display
export DISPLAY=:$display
# The fixed container name guarantees one browser per profile, so a leftover lock is stale.
rm -f /profile/chromium/Singleton*
openbox >/tmp/openbox.log 2>&1 &

case $mode in
    login)
        printf '%s\n' "${VNC_PASSWORD:?}" > /tmp/vnc-password
        unset VNC_PASSWORD
        x11vnc -display "$DISPLAY" -localhost -rfbport 5900 -forever -shared -noxdamage \
            -passwdfile /tmp/vnc-password >/tmp/x11vnc.log 2>&1 &
        websockify --web /usr/share/novnc 6080 127.0.0.1:5900 >/tmp/websockify.log 2>&1 &
        chromium --user-data-dir=/profile/chromium --password-store=basic --no-first-run \
            --no-default-browser-check --disable-quic --start-maximized "$@" >/tmp/chromium.log 2>&1 &
        browser=$!
        # Chromium drops unsaved cookies on SIGTERM; closing its windows saves them.
        close_windows() {
            for _ in 1 2 3 4 5 6 7; do
                kill -0 "$browser" 2>/dev/null || return 0
                xdotool key --clearmodifiers alt+F4 || true
                sleep 1
            done
            kill -TERM "$browser" 2>/dev/null || true
        }
        trap close_windows TERM INT
        # A trapped signal interrupts wait; wait again until Chromium has really exited.
        while kill -0 "$browser" 2>/dev/null; do wait "$browser" || true; done
        ;;
    test)
        node guard.test.mjs
        if [[ -f /config/sites.test.mjs ]]; then node /config/sites.test.mjs; fi
        ;;
    serve) exec node serve.mjs ;;
    check) exec node check.mjs "$@" ;;
    *) echo "Unknown mode: $mode" >&2; exit 2 ;;
esac
