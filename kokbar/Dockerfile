# kokbar receiver — Python standard library only, no dependencies.
FROM python:3.12-alpine

WORKDIR /src
COPY pyproject.toml README.md LICENSE ./
COPY server ./server
COPY releases /opt/kokbar/releases
RUN pip install --no-cache-dir . && rm -rf /src && adduser -D -u 1000 kokbar && mkdir /data && chown kokbar /data

# GET /kokbar.js serves releases/<KOKBAR_VERSION>/kokbar.js — the release workflow passes the tag's version.
ARG KOKBAR_VERSION=1.0.45

# Inside the container we must bind 0.0.0.0; publish the port on the host's 127.0.0.1 only (see compose.yaml).
# The receiver allows a non-loopback bind only in a container (/.dockerenv · /run/.containerenv) or with KOKBAR_I_KNOW_PUBLIC=1
# (set here for runtimes without those files — the image is the container case).
ENV KOKBAR_BIND=0.0.0.0 \
    KOKBAR_I_KNOW_PUBLIC=1 \
    KOKBAR_PORT=8790 \
    KOKBAR_DIR=/data \
    KOKBAR_MODE=continuous \
    KOKBAR_VERSION=$KOKBAR_VERSION \
    KOKBAR_RELEASES=/opt/kokbar/releases \
    KOKBAR_FORGE_DIR=off \
    PYTHONDONTWRITEBYTECODE=1

USER kokbar
WORKDIR /data
VOLUME /data
EXPOSE 8790
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO- http://127.0.0.1:8790/ping || exit 1
ENTRYPOINT ["kokbar"]
CMD ["serve"]
