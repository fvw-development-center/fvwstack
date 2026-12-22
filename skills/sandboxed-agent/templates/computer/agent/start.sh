#!/bin/bash
# Inside the agent's container: no network, only the model relay and, if it has one, the browser's socket.
set -euo pipefail
umask 077
if [[ -n ${AGENT_DESKTOP:-} && -z ${DISPLAY:-} ]]; then
    exec dbus-run-session -- xvfb-run -a -s '-screen 0 1280x800x24 -nolisten tcp' /bin/bash "$0"
fi
export HOME=/tmp PATH="/opt/computer/agent:$PATH" PI_CODING_AGENT_DIR=/tmp/omp
. /opt/computer/agent/model.sh
connect_model 127.0.0.1:14000
bun /opt/computer/browser/relay.mjs 127.0.0.1:14000 /run/model/model.sock &
tools=read,grep,glob,bash
extra=()
if [[ -n ${AGENT_DESKTOP:-} ]]; then
    openbox >/tmp/openbox.log 2>&1 &
    tools+=,eval
    extra=(--config /opt/computer/agent/desktop.yml)
fi
{
    cat /opt/computer/agent/RULES.md
    if [[ -S /run/browser/browser.sock ]]; then cat /opt/computer/agent/BROWSER.md; fi
    cat /instructions.md
} > /tmp/instructions.md
cd /work
exec omp -p --no-session --no-tools --no-skills --no-rules --no-context-files --offline --tools "$tools" "${extra[@]}" \
    --append-system-prompt /tmp/instructions.md --model "$AGENT_MODEL" --max-time "${AGENT_MINUTES}m" \
    'Do the task in /work/task.json as your instructions describe. Write /work/result.json, then reply with one line.'
