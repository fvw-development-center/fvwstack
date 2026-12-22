# Sourced: points omp at the model gateway through ADDRESS, with the token in MODEL_GATEWAY_TOKEN.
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
