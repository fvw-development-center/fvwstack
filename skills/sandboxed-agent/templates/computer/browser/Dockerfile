# Holds only tools. The kit's own files are mounted, so a changed guard never waits for a rebuild.
FROM debian:trixie-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates chromium fonts-liberation fonts-noto-color-emoji nodejs novnc openbox tzdata websockify x11vnc xdotool xvfb \
    && rm -rf /var/lib/apt/lists/*
ENV HOME=/tmp
WORKDIR /opt/computer/browser
ENTRYPOINT ["/bin/bash", "/opt/computer/browser/start.sh"]
