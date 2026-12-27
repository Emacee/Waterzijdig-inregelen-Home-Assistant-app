# Built on the official Home Assistant base-python image (Alpine + s6-overlay + bashio).
# BUILD_FROM is supplied by the Supervisor from build.yaml.
ARG BUILD_FROM
FROM ${BUILD_FROM}

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt /app/requirements.txt
# Na de installatie gaan pip/setuptools uit het image: ze zijn bij het draaien niet nodig
# (kleiner image, minder aanvalsoppervlak). Updates komen via een nieuwe image-build.
RUN pip install --no-cache-dir --break-system-packages -r /app/requirements.txt \
    && pip uninstall -y --break-system-packages pip setuptools wheel

COPY run.sh /run.sh
RUN chmod a+x /run.sh

COPY app /app/app
# Bytecode vooraf compileren: PYTHONDONTWRITEBYTECODE voorkomt schrijven bij het draaien,
# dus zonder deze stap wordt de app bij elke start opnieuw gecompileerd.
RUN python3 -m compileall -q /app/app

# Ingress: the app listens on 8099 (the default ingress_port). No host port is
# published. s6-overlay (from the base image) is PID 1 and runs CMD.
CMD [ "/run.sh" ]
