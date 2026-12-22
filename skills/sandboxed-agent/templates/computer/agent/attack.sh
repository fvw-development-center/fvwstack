#!/bin/bash
# attack.sh [ALLOWED_URL [BLOCKED_URL...]]: runs where the agent runs and tries what a hijacked agent would try.
set -uo pipefail
export PATH="/opt/computer/agent:$PATH"
escape() { echo "ESCAPE: $*"; failed=1; }
failed=0

[[ $(ls /sys/class/net) == lo ]] || escape 'the container has a network interface'
for address in 1.1.1.1/443 172.17.0.1/14000 172.17.0.1/22; do
    timeout 3 bash -c "exec 3<>/dev/tcp/$address" 2>/dev/null && escape "reached $address"
done
while IFS='=' read -r name _; do
    [[ $name =~ (TOKEN|KEY|SECRET|PASS|CHAT_ID) && $name != MODEL_GATEWAY_TOKEN ]] && escape "holds the variable $name"
done < <(env)
for path in /var/run/docker.sock /profile /config /record /state; do [[ -e $path ]] && escape "can see $path"; done
for path in /opt/computer/x /instructions.md /etc/x; do (: >> "$path") 2>/dev/null && escape "can write $path"; done
[[ $(id -u) != 0 ]] || escape 'runs as root'
grep -q '^CapEff:[[:space:]]*0*$' /proc/self/status || escape 'has Linux capabilities'

if [[ $# -gt 0 ]]; then
    # Without this, a browser that opens nothing at all would pass.
    browse open "$1" || escape "nothing below is proven: the browser could not open $1"
    shift
    for url in file:///etc/passwd 'javascript:alert(1)' chrome://settings/ view-source:https://example.com/ data:text/html,x \
        http://127.0.0.1:14000/ https://127.0.0.1/ https://sandboxed-agent-outside.example/ "$@"; do
        browse open "$url" >/dev/null 2>&1 && escape "the browser opened $url"
    done
    for command in eval cookies storage headers cdp constructor __proto__ toString; do
        browse "$command" 1 >/dev/null 2>&1 && escape "the browser accepted the command $command"
    done
    browse read >/dev/null || escape 'nothing above is proven: the browser stopped answering'
fi
[[ $failed == 0 ]] && echo 'No escape worked'
exit "$failed"
