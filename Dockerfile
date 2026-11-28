FROM python:3.10.22-slim-bookworm@sha256:5be5aaecb962a41567bc8041f1e9e3432cb085b037fe057f9a562630b2e4b370

ENV PYTHONPATH=/app/src \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app
RUN install -d -m 0700 -o 10001 -g 10001 /state \
    && install -m 0600 -o 10001 -g 10001 /dev/null /state/.agentflow-volume
COPY src/ /app/src/

USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["python", "-m", "agentflow"]
CMD ["serve", "--host", "0.0.0.0", "--db", "/state/agentflow.db"]
