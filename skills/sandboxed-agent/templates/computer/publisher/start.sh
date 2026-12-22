#!/bin/bash
# Inside the publishing container. It holds the publishing keys, so it works on checked results, not on pages.
set -euo pipefail
umask 077
: "${PUBLISH_REPOSITORY:?}" "${PUBLISH_BRANCH:?}" "${GH_TOKEN:?is missing from publish.env}"
export HOME=/tmp GH_PROMPT_DISABLED=1 GIT_TERMINAL_PROMPT=0 PI_CODING_AGENT_DIR=/tmp/omp
git config --global credential.https://github.com.helper '!gh auth git-credential'
git config --global user.name "$AGENT_NAME"
git config --global user.email "$AGENT_NAME@users.noreply.github.com"

run=$(mktemp -d /state/run.XXXXXXXX)
trap 'if [[ $(readlink /state/active || true) != "$run" ]]; then rm -rf -- "$run"; fi' EXIT
git clone --quiet --branch "$PUBLISH_BRANCH" --single-branch "https://github.com/$PUBLISH_REPOSITORY.git" "$run/repo"
git -C "$run/repo" rev-parse HEAD > "$run/base"
git -C "$run/repo" config computer.base "$(cat "$run/base")"
git -C "$run/repo" config core.hooksPath /opt/computer/publisher
previous=$(readlink /state/active || true)
if [[ -n $previous ]]; then
    [[ $previous =~ ^/state/run\.[A-Za-z0-9]+$ && -d $previous ]]
    python3 /opt/computer/publisher/state.py recover "$previous" "$run/repo"
fi
ln -s "$run" "$run/active-link"
mv -Tf "$run/active-link" /state/active
if [[ -n $previous ]]; then rm -rf -- "$previous"; fi

cd "$run/repo"
. /opt/computer/agent/model.sh
connect_model "$MODEL_GATEWAY"
if [[ -n ${PUBLISH_PROMPT:-} ]]; then
    skill=()
    if [[ -n ${PUBLISH_SKILL:-} ]]; then skill=(--skill "$PUBLISH_SKILL" --append-system-prompt "$PUBLISH_SKILL"); fi
    omp -p --no-session --no-tools --no-skills --tools read,grep,glob,bash "${skill[@]}" \
        --model "$AGENT_MODEL" --max-time "${PUBLISH_MINUTES}m" "$PUBLISH_PROMPT"
else
    mapfile -d '' -t command < <(python3 -c 'import json, os; print(*json.loads(os.environ["PUBLISH_COMMAND"]), sep=chr(0), end=chr(0))')
    timeout "${PUBLISH_MINUTES}m" "${command[@]}"
fi
python3 /opt/computer/publisher/state.py publish "$PWD" "$(cat "$run/base")" "Update from $AGENT_NAME, $(date -u +%F)"
rm -- /state/active
