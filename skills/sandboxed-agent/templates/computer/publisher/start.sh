#!/bin/bash
# Inside the publishing container. It holds the publishing keys, so it works on checked results, not on pages.
# In a rehearsal it has none, and works on a copy of the owner's local commit.
set -euo pipefail
umask 077
export HOME=/tmp GH_PROMPT_DISABLED=1 GIT_TERMINAL_PROMPT=0 PI_CODING_AGENT_DIR=/tmp/omp
. /opt/computer/agent/common.sh
tools=read,grep,glob,bash
extra=()
use_desktop
git config --global user.name "$AGENT_NAME"
git config --global user.email "$AGENT_NAME@users.noreply.github.com"

if [[ -n ${REHEARSAL:-} ]]; then
    run=/state/rehearsal
else
    : "${GH_TOKEN:?is missing from publish.env}"
    git config --global credential.https://github.com.helper '!gh auth git-credential'
    run=$(mktemp -d /state/run.XXXXXXXX)
    trap 'if [[ $(readlink /state/active || true) != "$run" ]]; then rm -rf -- "$run"; fi' EXIT
    git clone --quiet --branch "$PUBLISH_BRANCH" --single-branch "https://github.com/$PUBLISH_REPOSITORY.git" "$run/repo"
fi
git -C "$run/repo" rev-parse HEAD > "$run/base"
git -C "$run/repo" config computer.base "$(cat "$run/base")"
git -C "$run/repo" config core.hooksPath /opt/computer/publisher
if [[ -z ${REHEARSAL:-} ]]; then
    previous=$(readlink /state/active || true)
    if [[ -n $previous ]]; then
        [[ $previous =~ ^/state/run\.[A-Za-z0-9]+$ && -d $previous ]]
        python3 /opt/computer/publisher/state.py recover "$previous" "$run/repo"
    fi
    ln -s "$run" "$run/active-link"
    mv -Tf "$run/active-link" /state/active
    if [[ -n $previous ]]; then rm -rf -- "$previous"; fi
fi

# Run the command in the JSON list $1.
listed() {
    local command
    mapfile -d '' -t command < <(python3 -c 'import json, sys; print(*json.loads(sys.argv[1]), sep=chr(0), end=chr(0))' "$1")
    timeout "${PUBLISH_MINUTES}m" "${command[@]}"
}
cd "$run/repo"
connect_model "$MODEL_GATEWAY"
if [[ -n ${PUBLISH_PROMPT:-} ]]; then
    cat /opt/computer/publisher/RULES.md ${PUBLISH_SKILL:+"$PUBLISH_SKILL"} > /tmp/rules.md
    if [[ -n ${PUBLISH_SKILL:-} ]]; then extra+=(--skill "$PUBLISH_SKILL"); fi
    extra+=(--append-system-prompt /tmp/rules.md)
    if [[ -n ${REHEARSAL:-} ]]; then
        PUBLISH_PROMPT+=' This is a rehearsal without publishing keys: prepare everything, but send, push and file nothing.'
    fi
    omp -p --no-session --no-tools --no-skills --tools "$tools" "${extra[@]}" \
        --model "$AGENT_MODEL" --max-time "${PUBLISH_MINUTES}m" "$PUBLISH_PROMPT"
else
    listed "$PUBLISH_COMMAND"
fi
if [[ $PUBLISH_CHECK != '[]' ]]; then listed "$PUBLISH_CHECK"; fi
python3 /opt/computer/publisher/state.py publish "$PWD" "$(cat "$run/base")" "Update from $AGENT_NAME, $(date -u +%F)"
if [[ -z ${REHEARSAL:-} ]]; then rm -- /state/active; fi
