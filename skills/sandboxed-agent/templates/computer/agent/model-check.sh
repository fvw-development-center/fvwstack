#!/bin/bash
# Runs where the agent runs and asks the model for one word, so a wrong model or token shows before the first run.
set -euo pipefail
export HOME=/tmp PI_CODING_AGENT_DIR=/tmp/omp
. /opt/computer/agent/common.sh
connect_model 127.0.0.1:14000
bun /opt/computer/browser/relay.mjs 127.0.0.1:14000 /run/model/model.sock &
cd /work
answer=$(omp -p --no-session --no-tools --no-skills --no-rules --no-context-files --offline \
    --model "$AGENT_MODEL" --max-time 2m 'Reply with the single word: ready')
[[ -n $answer ]] || { echo 'The model gave no answer' >&2; exit 1; }
echo "$AGENT_MODEL answered"
