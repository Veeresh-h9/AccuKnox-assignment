FROM python:3.12-slim-bookworm
LABEL org.opencontainers.image.source="https://github.com/Veeresh-h9/AccuKnox-assignment" org.opencontainers.image.licenses="Apache-2.0"
RUN apt-get update && apt-get install -y --no-install-recommends fortune-mod fortunes-min cowsay \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 wisecow \
    && useradd --no-create-home --uid 10001 --gid 10001 --shell /usr/sbin/nologin wisecow
ENV PATH="/usr/games:${PATH}" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=4499
WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py
USER 10001:10001
EXPOSE 4499
ENTRYPOINT ["python3", "/app/app.py"]
