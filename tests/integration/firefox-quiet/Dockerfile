# Firefox ESR as Debian trixie ships it, plus what the quiet-Firefox checks
# need to watch it (tests/integration/test-firefox-quiet.sh, DEC-PHASE13-116).
FROM debian:trixie
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    firefox-esr xvfb xauth tcpdump python3 iproute2 procps ca-certificates dbus-x11 \
    fonts-dejavu-core xfwm4 xfconf x11-utils xterm python3-lz4 \
 && rm -rf /var/lib/apt/lists/*
