#!/usr/bin/with-contenv bashio
# Home Assistant supplies /data/options.json; projects and floorplans live in /data
# (and are therefore part of every Home Assistant backup).
export OPTIONS_FILE="/data/options.json"
export DATA_DIR="/data"

bashio::log.info "Starting Waterzijdig Inregelen on :8099 (ingress)"

# Ingress-verkeer komt altijd van de Supervisor-proxy op 172.30.32.2; andere containers op
# het hassio-netwerk worden geweigerd. Geen --proxy-headers: X-Forwarded-For zou het
# afzenderadres anders laten vervalsen.
export ALLOWED_CLIENTS="172.30.32.2"

LOG_LEVEL="$(bashio::config 'log_level')"
# Toegangsregels per request alleen bij debug: scheelt schrijfwerk naar het Supervisor-log.
ACCESS_LOG="--no-access-log"
if [ "${LOG_LEVEL}" = "debug" ]; then ACCESS_LOG="--access-log"; fi

# Eén proces (geen workers): de app bedient één gebruiker tegelijk. --limit-concurrency begrenst
# het geheugen bij een stortvloed aan verzoeken (daarboven 503); --lifespan off omdat de app
# geen opstart-/afsluittaken heeft.
cd /app || exit 1
exec python3 -m uvicorn app.main:app \
    --host 0.0.0.0 \
    --port 8099 \
    --no-server-header \
    --no-proxy-headers \
    --lifespan off \
    --limit-concurrency 32 \
    --backlog 64 \
    --timeout-graceful-shutdown 5 \
    ${ACCESS_LOG} \
    --log-level "${LOG_LEVEL}"
