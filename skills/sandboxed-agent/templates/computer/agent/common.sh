# Sourced by the agent's and the publisher's start.sh.

# Restart the calling script on a virtual screen, if the settings ask for one.
use_desktop() {
    if [[ -z ${AGENT_DESKTOP:-} ]]; then return; fi
    if [[ -z ${DISPLAY:-} ]]; then
        exec dbus-run-session -- xvfb-run -a -s '-screen 0 1280x800x24 -nolisten tcp' /bin/bash "$0"
    fi
    openbox >/tmp/openbox.log 2>&1 &
    tools+=,eval
    extra+=(--config /opt/computer/agent/desktop.yml)
}

# Point omp at the model gateway at ADDRESS, with the token in MODEL_GATEWAY_TOKEN.
connect_model() {
    mkdir -p "$PI_CODING_AGENT_DIR"
    cat > "$PI_CODING_AGENT_DIR/models.yml" <<EOF
providers:
  ${AGENT_MODEL%%/*}:
    baseUrl: http://$1
    transport: pi-native
    apiKey: MODEL_GATEWAY_TOKEN
EOF
}
