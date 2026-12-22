# The agent's machine, also used to publish. Holds only tools.
FROM oven/bun:1.4.5-debian

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates dbus-x11 gh git jq openbox python3 util-linux x11-utils xauth xdotool xterm xvfb \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/omp
RUN bun add --exact @oh-my-pi/pi-coding-agent@19.7.1 \
    && ln -s /opt/omp/node_modules/@oh-my-pi/pi-coding-agent/dist/cli.js /usr/local/bin/omp
ENV HOME=/tmp
WORKDIR /tmp
