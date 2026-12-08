# kokjip relay — official Python image + this folder, nothing else installed.
#   docker build -t kokjip kokjip
# Run it behind an HTTPS reverse proxy: deploy/compose.yaml (kokjip + Caddy), docs/self-host.md.
# Inside a container the relay listens on the container interface, so the mounted kokjip.toml needs
#   host = "0.0.0.0", allow_public_bind = true, data = "/data", trust_proxy = true, trusted_proxies = [<proxy address>]
# and the port must never be published to the outside — only to the proxy's network or 127.0.0.1.
FROM python:3.12-slim

ARG KOKJIP_VERSION=0.1.0
LABEL org.opencontainers.image.title="kokjip" \
      org.opencontainers.image.description="kokjip relay — client feedback from your site to GitHub, Slack, mail, webhooks, Atelier" \
      org.opencontainers.image.version="${KOKJIP_VERSION}" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.source="https://github.com/csh-caplanet/kokbar"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/opt/kokjip \
    KOKJIP_CONFIG=/config/kokjip.toml

WORKDIR /opt/kokjip
COPY kokjip/ kokjip/
COPY widget/ widget/
COPY LICENSE ./

RUN useradd --system --uid 10001 --home /data --shell /usr/sbin/nologin kokjip \
 && mkdir -p /data /config && chown kokjip /data

USER kokjip
VOLUME ["/data"]
EXPOSE 8794

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python3 -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8794/health', timeout=4).status == 200 else 1)"

CMD ["python3", "-P", "-m", "kokjip", "serve"]
