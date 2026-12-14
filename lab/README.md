# Throwaway Icinga Director for testing this library.
#
# The stack itself is upstream and NOT vendored here:
#   https://github.com/Icinga/icinga-compose
# Pinned to the commit this guide was written and tested against; it serves the
# versions the library is verified with:
#
#   Director 1.12.1  Icinga 2 2.16.7  Icinga Web 2 2.14.1  IcingaDB 1.6.0
#
# Director ships in the icinga/icingaweb2 image. A separate `director` container
# runs the kickstart, import and deploy in the background, so no clicking
# through the web UI is needed.
#
# Usage (podman; with docker use `docker compose` instead of `podman-compose`):
#
#   git clone https://github.com/Icinga/icinga-compose.git lab/upstream
#   cd lab/upstream
#   git checkout b6b90ddb3a9724d90c003fabda3a70c9135ff2bf
#   cp .env.example .env
#   # set in .env:
#   #   COMPOSE_PROFILES=mysql
#   #   ICINGA_HOSTNAME=icinga2
#   #   ICINGA_TAG=2.16.7
#   #   ICINGAWEB_TAG=2.14.1
#   #   ICINGADB_TAG=1.6.0
#
# The default port 8080 is often taken. Change it in place, do NOT use a
# compose override: `ports` is a list and podman-compose appends to it, so you
# end up publishing both ports and the start fails on the taken one.
#
#   sed -i 's/127.0.0.1:8080:8080/127.0.0.1:8088:8080/' services/icingaweb.yml
#
#   podman-compose up -d
#
# Then run the suite:
#
#   ICINGA_URL=http://127.0.0.1:8088 ICINGA_DIRECTOR_PATH=director \
#     python3 tests/run_against_lab.py
#
# Waiting for the Director to be ready: the `director` container does the
# kickstart on first start. Watch it settle, or poll the API:
#
#   podman logs -f icinga-compose_director_1
#   curl -su icingaadmin:icinga -H 'Accept: application/json' \
#     http://127.0.0.1:8088/director/hosts
#
# Credentials: icingaadmin / icinga
#
# TLS: to test verify/timeout, put a TLS terminator in front. The Icinga Web
# image has ssl.load and a snakeoil vhost, but no published 443 port, so the
# terminator is a separate throwaway container (tls/ holds cert and nginx.conf):
#
#   cd scratch/tls && podman run -d --name lab-tls \
#     --network icinga-compose_default -p 127.0.0.1:8443:8443 ...
#
# It needs a CA with keyUsage (some OpenSSL/Python combos reject a CA without
# it), and it must sit in the compose network to reach "icingaweb:8080".
# Then: ICINGA_TLS_URL=https://localhost:8443 ICINGA_CA=scratch/tls/ca.crt \
#       python3 tests/check_tls.py
#
#
# Three things that cost time otherwise:
#   * The API lives under /director, NOT /icingaweb2/director.
#   * Without "Accept: application/json" the API answers with HTML.
#   * A second POST /director/config/deploy while one is running answers 500
#     "already an ongoing package update in progress", and during the reload
#     "Icinga is reloading". Expected, not a bug.
#
# The lab is disposable: `podman-compose down -v` removes it including data.
